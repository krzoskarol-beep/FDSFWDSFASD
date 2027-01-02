import pytest

from quant_lab import context, db, lab
from quant_lab.market_data import MarketDataEngine
from quant_lab.tests.fixtures import synthetic_panel


@pytest.fixture(scope="session")
def panel():
    return synthetic_panel(2600)


@pytest.fixture(scope="session")
def ctx(panel):
    return context.build(panel)


def store_panel(conn, panel, interval="1h", source="test_fixture"):
    eng = MarketDataEngine(conn, providers=[])
    for s in panel["close"].columns:
        f = __import__("pandas").DataFrame({k: panel[k][s] for k in ["open", "high", "low", "close", "volume", "taker_buy"]})
        f = f.reset_index().rename(columns={"index": "ts"})
        eng.store(s, interval, f, source)


@pytest.fixture()
def labdb(tmp_path, panel):
    conn = db.connect(tmp_path / "lab.sqlite")
    lab.init_population(conn)
    store_panel(conn, panel)
    return conn, tmp_path
