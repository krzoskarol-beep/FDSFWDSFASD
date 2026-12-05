import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import alw  # noqa: E402,F401  (dodaje ../cnc-beton do ścieżki)
from alw import cfg_drewno  # noqa: E402


@pytest.fixture
def cfg():
    return cfg_drewno()
