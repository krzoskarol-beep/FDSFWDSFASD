import pandas as pd
import pytest

from market_monitor import sessions


@pytest.mark.parametrize("stamp,expected", [
    ("2026-12-15T20:59Z", False),
    ("2026-12-15T21:12Z", False),
    ("2026-12-15T22:00Z", True),
    ("2026-12-16T00:43Z", True),
    ("2026-12-16T14:30Z", False),
    ("2026-12-25T22:30Z", False),
    ("2026-12-12T22:37Z", False),
])
def test_paper_run_window(stamp, expected):
    assert sessions.paper_run_window(pd.Timestamp(stamp)) is expected
