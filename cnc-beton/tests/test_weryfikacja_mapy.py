"""Warunki dopuszczenia korekty przez weryfikację mapy (autolevel.verify.wymagaj)."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from autolevel import verify
from autolevel.config import Konfiguracja
from autolevel.heightmap import Mapa


def _mapa():
    m = Mapa.siatka(0, 400, 5, 0, 600, 7, sonda_dx=60, wco_g54=[100, 50, -80])
    for i, j, x, y in m.punkty():
        m.z_wyzw[j][i] = 15.0
    return m


def _plik(tmp_path, m, **zmiany):
    w = {"format": "alcnc-verify/1", "mapa": m.skrot(), "ok": True, "max_abs_delta": 0.02,
         "utworzono": datetime.now(timezone.utc).isoformat()}
    w.update(zmiany)
    p = tmp_path / "wer.json"
    p.write_text(json.dumps(w), encoding="utf-8")
    return p


def test_swieza_pozytywna_weryfikacja_dopuszcza(tmp_path, cfg):
    m = _mapa()
    assert verify.wymagaj(_plik(tmp_path, m), m, cfg)["ok"]
    assert verify.wymagaj(_plik(tmp_path, m), m)["ok"]                    # bez cfg: wartości domyślne


def test_stara_weryfikacja_nie_dopuszcza(tmp_path, cfg):
    m = _mapa()
    teraz = datetime.now(timezone.utc)
    p = _plik(tmp_path, m)
    po_limicie = teraz + timedelta(minutes=cfg.max_wiek_weryfikacji_min + 5)
    with pytest.raises(verify.BladWeryfikacji, match="limit 60 min"):
        verify.wymagaj(p, m, cfg, teraz=po_limicie)
    assert verify.wymagaj(p, m, cfg, teraz=teraz + timedelta(minutes=cfg.max_wiek_weryfikacji_min - 5))["ok"]
    bez_limitu = Konfiguracja(max_wiek_weryfikacji_min=0)
    assert verify.wymagaj(p, m, bez_limitu, teraz=teraz + timedelta(days=30))["ok"]


def test_data_bez_strefy_i_nieczytelna(tmp_path, cfg):
    m = _mapa()
    m.utworzono = "2020-01-01T00:00:00"
    naiwna = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    assert verify.wymagaj(_plik(tmp_path, m, utworzono=naiwna), m, cfg)["ok"]
    with pytest.raises(verify.BladWeryfikacji, match="bez czytelnej daty"):
        verify.wymagaj(_plik(tmp_path, m, utworzono="wczoraj"), m, cfg)


@pytest.mark.parametrize("zmiany,czego", [
    (dict(format="cos-innego"), "nie jest plik weryfikacji"),
    (dict(mapa="inna"), "innej mapy"),
    (dict(ok=False), "NEGATYWNA"),
    (dict(utworzono="1999-01-01T00:00:00+00:00"), "starsza niż mapa"),
])
def test_pozostale_odmowy(tmp_path, cfg, zmiany, czego):
    m = _mapa()
    with pytest.raises(verify.BladWeryfikacji, match=czego):
        verify.wymagaj(_plik(tmp_path, m, **zmiany), m, cfg)
    with pytest.raises(verify.BladWeryfikacji, match="brak pliku"):
        verify.wymagaj(tmp_path / "nie_ma.json", m, cfg)
