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
    assert w["oz"] == pytest.approx(15.0, abs=0.05)          # C_P − L, z czujnika, nie z dopasowania
    assert w["wco"] == pytest.approx(w["wco_mapy"])          # G10 ze skanu zostało w nadzorze
    s = Sesja.wczytaj(sesja)
    assert s.oz(w["mapa"]) == pytest.approx(w["oz"])
    assert s.frez["z_cz"] == w["z_cz"]
    assert s.kal["D"] != 0


def test_wzorzec_po_g10_w_tym_samym_ukladzie():
    """Dwa pomiary wzorca przy ustawionym G54 dają ten sam punkt. Z raportu jest maszynowe i przesuwa się o WCO,
    różnica między pomiarami zostaje zerem."""
    from nadzor.nadzorca import Nadzorca
    from nadzor.scenariusze import WirtualnyGrblBeton, pomiar_wzorca, przesuniecie_ramy, sonda_wirtualna, ustawienia
    from nadzor.wirtualny import Material
    m = WirtualnyGrblBeton(Material(d_narz=6.0))
    n = Nadzorca(m, None, ustawienia())
    n.wyslij(["G10 L2 P1 X100 Y50 Z-80", "G54"])
    a = pomiar_wzorca(n, m.wzorzec, sonda=sonda_wirtualna(m))
    b = pomiar_wzorca(n, m.wzorzec, sonda=sonda_wirtualna(m))
    assert przesuniecie_ramy(a, b) == pytest.approx((0.0, 0.0), abs=0.02)
    assert a["wierzch"] == pytest.approx(m.wzorzec.h - m.sonda[2] - 80.0, abs=0.05)


def test_uruchom_sekcjami_na_wirtualnym_porcie(tmp_path):
    """Ta sama droga co `nadzor uruchom`: CAM, mapa, oz, G10, sekcje. Zamiast kabla – wirtualny grblHAL."""
    from types import SimpleNamespace
    from autolevel.config import Konfiguracja
    from autolevel.cykl import L0, SONDA_DZ
    from autolevel.przebieg import skanuj
    from autolevel import sim as S
    from autolevel import toolcal
    from nadzor.__main__ import uruchom_na_porcie
    from nadzor.nadzorca import Nadzorca
    from nadzor.scenariusze import WirtualnyGrblBeton, ustawienia
    from nadzor.wirtualny import Material
    pw = S.nachylona(ax=0.004, ay=-0.002)
    cfg = Konfiguracja()
    m, _ = skanuj(pw, cfg, x0=70, x1=170, y0=70, y1=150, krok=50, maszyna=S.SimMaszyna(pw, sonda_dz=SONDA_DZ))
    mapa = tmp_path / "mapa.json"
    m.zapisz(mapa)
    kal = tmp_path / "kal.json"
    toolcal.zapisz({"format": "alcnc-toolcal/1", "oz": 15.0, "mapa": m.skrot(), "rozrzut": 0.0,
                    "punkty": [], "narzedzie": "test"}, kal)
    z = tmp_path / "zadanie.nc"
    z.write_text("\n".join(_cam(n=2)) + "\n", encoding="utf-8")
    wer = tmp_path / "wer.json"
    import json
    from datetime import datetime, timezone
    wer.write_text(json.dumps({"format": "alcnc-verify/1", "mapa": m.skrot(), "ok": True, "max_abs_delta": 0.01,
                               "utworzono": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
    mg = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(mg, None, ustawienia())
    a = SimpleNamespace(bez_czujnika=True, mapa=str(mapa), kalibracja=str(kal), weryfikacja=str(wer),
                        bez_weryfikacji=False, plik=str(z), kontury=2, port=None)
    kod, wyn = uruchom_na_porcie(a, nadzorca=n, pytaj=lambda t: None)
    assert kod == 0 and wyn["koniec"] == "zakonczone"
    assert mg.wco == pytest.approx(m.wco_g54)
    assert L0 == 40.0


def test_rysunek_wspornika(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
    import czujnik_dlugosci as R
    w = R.wymiary()
    assert w["polka"] > 20 and w["skok"] == 6.5
    dxf = R.dxf_wspornika(tmp_path / "wspornik.dxf")
    assert "LWPOLYLINE" in dxf.read_text(encoding="utf-8")
    import ezdxf
    otwory = list(ezdxf.readfile(dxf).modelspace().query("CIRCLE"))
    assert len(otwory) == 2
    assert all(o.dxf.radius == pytest.approx(1.7) for o in otwory)
    assert otwory[1].dxf.center.x - otwory[0].dxf.center.x == pytest.approx(12)
    assert all(o.dxf.center.y + w["wsp_z"][0] == pytest.approx(65) for o in otwory)
    png = R.arkusz(tmp_path / "arkusz.png")
    assert png.stat().st_size > 1000


def test_cli_cykl(tmp_path):
    z = tmp_path / "zadanie.nc"
    z.write_text("\n".join(_cam(n=2)) + "\n", encoding="utf-8")
    sesja = tmp_path / "s.json"
    assert main(["cykl", str(z), "--sesja", str(sesja), "--glebokosc", "0.5"]) == 0
    assert sesja.is_file()
