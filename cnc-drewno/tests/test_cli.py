"""CLI od pliku do pliku na symulatorze – tak, jak operator przechodzi przez ioSender."""
import json

from alw.__main__ import main
from alw import krazek as K
from alw.przebieg_drewno import maszyna_z_krazkiem, skanuj, zadanie
from alw.sim_drewno import garb, plyta
from autolevel import MARKER
from autolevel.probe_program import program_punktow  # noqa: F401

import parametry as P


def test_cli_tryb_plaski(tmp_path, cfg):
    cam = tmp_path / "napis.nc"
    cam.write_text("\n".join(zadanie()) + "\n")
    assert main(["z0", "-o", str(tmp_path / "z0.nc")]) == 0
    k = K.Krazek()
    pw = plyta(z0=4.0)
    sm = maszyna_z_krazkiem(pw, k)
    sm.wykonaj(["G90 G0 X200 Y300 Z40", f"G0 Z{4.0 + k.h + 3}"])
    sm.wykonaj((tmp_path / "z0.nc").read_text().splitlines())
    assert main(["plaskosc-program", "--zadanie", str(cam), "-o", str(tmp_path / "pl.nc")]) == 0
    sm.log.clear(); sm.raport_hash()
    sm.wykonaj((tmp_path / "pl.nc").read_text().splitlines())
    (tmp_path / "pl.log").write_text(sm.tekst_logu())
    assert main(["plaskosc-ocen", "--zadanie", str(cam), str(tmp_path / "pl.log"), "-o",
                 str(tmp_path / "pl.json")]) == 0
    assert json.loads((tmp_path / "pl.json").read_text())["ok"]
    assert main(["przygotuj", str(cam), "--grubosc", "19", "--podklad", "-o", str(tmp_path / "out.nc")]) == 0
    out = (tmp_path / "out.nc").read_text()
    assert MARKER in out and out.count("G38.5") == 2
    assert main(["przygotuj", str(cam), "--grubosc", "0.8", "-o", str(tmp_path / "x.nc")]) == 1


def test_cli_miedzywezly(tmp_path, cfg):
    pw = garb(plyta(ax=0.002), 250.0, 150.0, 25.0, 0.4)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX)
    m.zapisz(tmp_path / "m.json")

    def wykonaj(nc, log):
        sm.log.clear(); sm.raport_hash()
        sm.wykonaj((tmp_path / nc).read_text().splitlines())
        (tmp_path / log).write_text(sm.tekst_logu())

    assert main(["miedzywezly-program", str(tmp_path / "m.json"), "-o", str(tmp_path / "t.nc")]) == 0
    wykonaj("t.nc", "t.log")
    assert main(["miedzywezly-ocen", str(tmp_path / "m.json"), str(tmp_path / "t.log"),
                 "--program-powtorki", str(tmp_path / "p.nc"), "-o", str(tmp_path / "m2.json")]) == 2
    wykonaj("p.nc", "p.log")
    assert main(["miedzywezly-ocen", str(tmp_path / "m.json"), str(tmp_path / "t.log"), "--powtorka",
                 str(tmp_path / "p.log"), "-o", str(tmp_path / "m2.json")]) == 0
    assert main(["brakujace-program", str(tmp_path / "m2.json"), "-o", str(tmp_path / "b.nc")]) == 0
    wykonaj("b.nc", "b.log")
    assert main(["brakujace-wczytaj", str(tmp_path / "m2.json"), str(tmp_path / "b.log"), "-o",
                 str(tmp_path / "m3.json")]) == 0
    assert main(["miedzywezly-program", str(tmp_path / "m3.json"), "-o", str(tmp_path / "t3.nc")]) == 0
    wykonaj("t3.nc", "t3.log")
    assert main(["miedzywezly-ocen", str(tmp_path / "m3.json"), str(tmp_path / "t3.log"), "-o",
                 str(tmp_path / "m4.json")]) == 0
