"""Kolizje akcesoriów pomiarowych z modelem 3D (CadQuery) – job „cad” w CI."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("cadquery")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cad"))
import akcesoria as A  # noqa: E402


def test_akcesoria_bez_kolizji_w_polozeniach_pracy():
    ok, tekst = A.raport()
    assert ok, tekst
    assert tekst.count("| OK |") == len(A.polozenia())
