"""Ruch całego cyklu (scripts/cykl_do_blendera.py): ciągłość, kolejność faz i prześwity nad akcesoriami.

Sprawdza odcinki (próbkowanie co 1 mm), nie tylko punkty końcowe: frez nie schodzi w obrys czujnika długości poza
pomiarem, stopka rozłożonej sondy nie siada na podkładce poza jej dotykiem (wykryte błędy: nagłówek programu sondy
i pierwszy zjazd programu po korekcie – oba zjeżdżały w bieżącym XY)."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

import geometria as G

ROOT = Path(__file__).resolve().parents[1]
R_FREZU = 3.0
R_STOPKI = 5.0


@pytest.fixture(scope="module")
def d(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("cykl_do_blendera", ROOT / "scripts" / "cykl_do_blendera.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.eksport(tmp_path_factory.mktemp("cykl") / "cykl.json")


def _probki(ruch):
    for a, b in zip(ruch, ruch[1:]):
        p, q = np.array(a[1:4]), np.array(b[1:4])
        n = max(1, int(np.ceil(np.linalg.norm(q - p))))
        for k in range(n + 1):
            yield p + (q - p) * k / n, b[4], b[6]


def test_fazy_w_kolejnosci_fizycznie_mozliwej(d):
    assert [f["nazwa"] for f in d["fazy"]] == ["skan", "podkladka", "wejscia", "schowanie", "czujnik", "grawer"]
    ruch = d["ruch"][next(i for i, r in enumerate(d["ruch"]) if r[4]):]   # przed rozłożeniem: tylko podjazd Z 40
    assert all(r[1:4] == [0.0, 0.0, 40.0] for r in d["ruch"][:len(d["ruch"]) - len(ruch)])
    sonda = {f: {r[4] for r in ruch if r[6] == f} for f in ("skan", "podkladka", "wejscia", "czujnik", "grawer")}
    assert sonda["skan"] == sonda["podkladka"] == sonda["wejscia"] == {True}          # to samo rozłożenie
    assert sonda["czujnik"] == sonda["grawer"] == {False}
    assert not any(r[5] for r in d["ruch"] if r[6] != "grawer")                      # wrzeciono tylko w grawerze


def test_czas_rosnie_i_w_zasiegu_okna(d):
    t = [r[0] for r in d["ruch"]]
    assert all(b >= a for a, b in zip(t, t[1:]))
    xs, ys = [r[1] for r in d["ruch"]], [r[2] for r in d["ruch"]]
    assert G.OKNO_G54_X[0] - 1e-6 <= min(xs) and max(xs) <= G.OKNO_G54_X[1] + 1e-6
    assert -10.0 - 1e-6 <= min(ys) and max(ys) <= 610.0 + 1e-6


def test_frez_nie_wchodzi_w_czujnik_poza_pomiarem(d):
    cx, cy = G.CZUJNIK_DL_G54
    for p, _, faza in _probki(d["ruch"]):
        if faza != "czujnik" and np.hypot(p[0] - cx, p[1] - cy) < G.CZUJNIK_DL_R + R_FREZU:
            assert p[2] > G.CZUJNIK_DL_H + 1.0, (faza, p)


def test_stopka_nie_siada_na_podkladce_poza_dotykiem(d):
    px, py = G.PODKLADKA_G54
    for p, sonda, faza in _probki(d["ruch"]):
        if sonda and np.hypot(p[0] + d["sonda_dx"] - px, p[1] - py) < G.PODKLADKA_R + R_STOPKI:
            z_stopki = p[2] + d["sonda_dz"]
            assert z_stopki >= G.PODKLADKA_H - 0.01 if faza == "podkladka" else z_stopki > G.PODKLADKA_H + 1.0, (faza, p)


def test_rowki_i_wyniki(d):
    assert len(d["rowki"]) == 9                                      # B(3) E T O(2) N + okrąg
    w = d["wyniki"]
    assert abs(w["gleb_min"] - w["gleb_cel"]) <= 0.1 and abs(w["gleb_max"] - w["gleb_cel"]) <= 0.1
    assert w["wejscia_ok"] and w["mapa_pkt"] == len(d["mapa"])


def test_cykl_json_w_repozytorium_zgodny_z_geometria():
    """Zapisany cad/out/blender_cykl/cykl.json ma być z scripts/cykl_do_blendera.py (nie ręczny, nie stary −62)."""
    import json
    p = ROOT / "cad" / "out" / "blender_cykl" / "cykl.json"
    assert p.is_file(), "brak cykl.json – uruchom: python scripts/cykl_do_blendera.py"
    d = json.loads(p.read_text(encoding="utf-8"))
    akc = d["akcesoria"]
    assert akc["czujnik_dlugosci"]["xy"] == list(G.CZUJNIK_DL_G54)
    assert akc["czujnik_dlugosci"]["h"] == G.CZUJNIK_DL_H
    assert [akc["wzorzec_poslizgu"]["xy"], akc["wzorzec_poslizgu_2"]["xy"]] == [list(w) for w in G.WZORCE_G54]
    cz = [r for r in d["ruch"] if r[6] == "czujnik"]
    assert cz[-1][1] == pytest.approx(G.CZUJNIK_DL_G54[0])
