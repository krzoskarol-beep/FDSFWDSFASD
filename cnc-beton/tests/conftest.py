"""Wspólne pomocniki testów – logika przebiegu w autolevel/przebieg.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from autolevel.config import Konfiguracja  # noqa: E402
from autolevel.przebieg import (GLEBOKOSC, graweruj, kalibruj, rozloz, skanuj,  # noqa: E402,F401
                                sonduj_punkty, weryfikuj)


@pytest.fixture
def cfg():
    return Konfiguracja()
