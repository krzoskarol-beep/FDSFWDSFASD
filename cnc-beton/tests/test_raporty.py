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


def test_raporty_bez_ujemnego_zera():
    """Kosmetyka z przeglądu: „−0,00” / „-0.00 %” w wygenerowanych raportach."""
    import re
    wzor = re.compile(r"(?<![\d,.])[-−]0[,.]0+(?![\d])")
    for nazwa in ("02_obliczenia.md", "09_weryfikacja.md", "07_symulacja.md", "11_nadzor_symulacja.md"):
        tekst = (ROOT / "docs" / nazwa).read_text(encoding="utf-8")
        assert not wzor.findall(tekst), nazwa


def _pl(x, n):
    return f"{x:.{n}f}".replace(".", ",")


def test_liczby_w_readme_i_docs10_zgodne_z_kodem():
    """Liczby przepisane ręcznie (README, docs/10) = kod. Przegląd: rozjazd 984,61/1012,60 USD i 113/114/116 N."""
    import re
    import weryfikacja as W
    sys.path.insert(0, str(ROOT))
    from nadzor.scenariusze import ustawienia
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    d10 = (ROOT / "docs" / "10_nadzor_ai.md").read_text(encoding="utf-8")
    bom = (ROOT / "bom" / "BOM.md").read_text(encoding="utf-8")
    maszyna = re.search(r"Maszyna \(rama\+napęd\+wrzeciono\+elektronika\+sonda\): ([\d.]+) USD", bom).group(1)
    stanowisko = re.search(r"\*\*Stanowisko: (\d+–\d+) USD\*\*", bom).group(1)
    assert f"**{maszyna.replace('.', ',')}**" in readme
    assert f"**{stanowisko}**" in readme
    f_slizg = W.poslizg()["F_slizg"]
    f_stat = W.poslizg()["F_stat_nowy"]
    u = ustawienia()
    for tekst in (readme, d10):
        assert f"{f_slizg:.0f} N" in tekst
        assert f"{f_stat:.0f} N" in tekst
        assert f"{_pl(u.f_dop, 1)} N" in tekst
        assert not re.search(r"\b11[34] N", tekst)
    assert f"{_pl(u.f_stop, 1)} N" in d10


def test_liczba_testow_w_readme_zgodna_z_pytest():
    """README podaje liczbę testów z sufitem – ma być równa liczbie, którą zbiera pytest (nie funkcji:
    parametryzacja robi z funkcji więcej testów). Rozjazd 298/325 z przeglądu nie ma prawa wrócić."""
    import re
    import subprocess
    w = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    n = int(re.search(r"(\d+) tests collected", w.stdout).group(1))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"beton **{n} zebranych**" in readme
    assert f"{n} testów pytest" in readme
