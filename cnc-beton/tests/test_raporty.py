"""Raporty generowane (docs/02, docs/07, docs/11) = pliki w repozytorium (przegląd W5: pokrycie generatorów).

CI sprawdza to też przez `git diff --exit-code`; tu ten sam warunek jest testem, więc generator raportu liczy się
do pokrycia i rozjazd dokumentu z kodem wychodzi już w `make testy`.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "calc"))


def _laduj(nazwa, plik):
    spec = importlib.util.spec_from_file_location(nazwa, plik)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_docs02_aktualne():
    import mechanika as M
    assert M.raport() == (ROOT / "docs" / "02_obliczenia.md").read_text(encoding="utf-8")


def test_docs07_aktualne(tmp_path, monkeypatch):
    S = _laduj("sim_raport_test", ROOT / "scripts" / "sim_raport.py")
    monkeypatch.setattr(S, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    S.main()
    nowy = (tmp_path / "docs" / "07_symulacja.md").read_text(encoding="utf-8")
    assert nowy == (ROOT / "docs" / "07_symulacja.md").read_text(encoding="utf-8")
    assert (tmp_path / "docs" / "img" / "sym_bledy.png").stat().st_size > 10_000


def test_docs11_aktualne(tmp_path, monkeypatch):
    import nadzor.__main__ as N
    monkeypatch.setattr(N, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    assert N.main(["raport"]) == 0
    nowy = (tmp_path / "docs" / "11_nadzor_symulacja.md").read_text(encoding="utf-8")
    assert nowy == (ROOT / "docs" / "11_nadzor_symulacja.md").read_text(encoding="utf-8")


def test_nadzor_uruchom_wymaga_czujnika(capsys):
    import nadzor.__main__ as N
    assert N.main(["uruchom", "--port", "/dev/null", "--plik", "x.nc"]) == 2
    assert "Czujnik mocy" in capsys.readouterr().err
