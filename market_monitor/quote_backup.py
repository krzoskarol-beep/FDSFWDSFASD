"""Opcjonalne źródło rezerwowe: pełne dzienne serie od drugiego dostawcy w CSV."""
import os
from pathlib import Path

import numpy as np
import pandas as pd

from . import datastore


def import_series(cache, symbol, folder, since, end):
    path = Path(folder) / (symbol + ".csv")
    if path.resolve().parent != Path(folder).resolve() or not path.is_file():
        return False
    frame = pd.read_csv(path, index_col="date", parse_dates=["date"])
    required = ["open", "high", "low", "close", "adj_close", "volume", "split"]
    if (not isinstance(frame.index, pd.DatetimeIndex) or not frame.index.is_unique
            or not frame.index.is_monotonic_increasing or not set(required) <= set(frame)):
        raise ValueError(f"Niewłaściwy format kopii danych {symbol}")
    data = frame[required].astype(float)
    if (not np.isfinite(data.to_numpy()).all() or datastore.bad_bar_mask(data).any()
            or (data.adj_close <= 0).any() or (data.volume < 0).any() or (data.split < 0).any()):
        raise ValueError(f"Błędne świece w kopii {symbol}")
    if data.empty or end not in data.index or (symbol not in ("SPY", "PLN=X") and len(data.loc[:since]) < 260):
        return False
    old = datastore._stored(cache, symbol)
    if len(old):
        if data.index[0] > old.index[0] or data.index[-1] < old.index[-1]:
            return False
        common = old.index.intersection(data.index)[-10:]
        if len(common) == 0 or (data.loc[common,"close"]/old.loc[common,"close"] - 1).abs().max() > .01:
            raise ValueError(f"Niezgodne ceny źródeł dla {symbol}")
    with cache:
        datastore._write(cache, symbol, data, "backup_csv", replace=True)
    return True


def fill_missing(cache, symbols, since, end):
    folder = os.environ.get("FORWARD_QUOTES_DIR")
    if not folder:
        return []
    if not Path(folder).is_dir():
        raise RuntimeError("Nie znaleziono katalogu FORWARD_QUOTES_DIR")
    return [s for s in symbols if import_series(cache, s, folder, since, end)]
