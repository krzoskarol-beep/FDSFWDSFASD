"""Kolizje akcesoriów pomiarowych z modelem 3D (CadQuery) – job „cad” w CI."""
import importlib.util
import sys
from pathlib import Path

import pytest

# skipif zamiast importorskip na poziomie modułu: test jest zbierany zawsze, więc liczba testów
# w README (test_raporty) nie zależy od tego, czy cadquery jest zainstalowane
pytestmark = pytest.mark.skipif(importlib.util.find_spec("cadquery") is None, reason="wymaga cadquery")


@pytest.fixture(scope="module")
def A():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
    import akcesoria
    return akcesoria


def test_akcesoria_bez_kolizji_w_polozeniach_pracy(A):
    ok, tekst = A.raport()
    assert ok, tekst
    assert tekst.count("| OK |") == len(A.polozenia())
