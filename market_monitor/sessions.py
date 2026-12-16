"""Sesje XNYS i walidacja danych wejściowych zamrożonej próby."""
from functools import lru_cache
import math

import exchange_calendars as xc
import numpy as np
import pandas as pd


@lru_cache(maxsize=1)
def nyse():
    return xc.get_calendar("XNYS")


def last_closed(now=None):
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now).tz_convert("UTC")
    cal = nyse()
    if now.date() > cal.last_session.date():
        raise RuntimeError("Zaktualizuj kalendarz XNYS")
    # Daj dostawcy 15 minut na opublikowanie pełnej świecy.
    i = cal.schedule["close"].searchsorted(now - pd.Timedelta(minutes=15), side="right") - 1
    if i < 0:
        raise RuntimeError("Data przed początkiem kalendarza XNYS")
    return cal.sessions[i]


def paper_run_window(now=None):
    """Fresh closed session, including UTC midnight, but never after the next open."""
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now).tz_convert("UTC")
    cal = nyse()
    day = last_closed(now)
    if day >= cal.last_session:
        return False
    return bool(now - cal.session_close(day) <= pd.Timedelta(hours=12)
                and now < cal.session_open(cal.next_session(day)))


def _prices(series, days, name):
    if series is None or not series.index.is_unique:
        raise RuntimeError(f"Brak jednoznacznej serii {name}")
    values = series.reindex(days)
    bad = (~np.isfinite(values)) | (values <= 0)
    if bad.any():
        raise RuntimeError(f"Brak prawidłowej ceny {name} na {days[bad][0].date()}")
    return values


def check_inputs(u, current, freeze, complete, share, online, now=None):
    expected = last_closed(now)
    end = min(complete, expected)
    if online and end < expected:
        raise RuntimeError(f"Nieaktualne notowania. Oczekiwana sesja {expected.date()}, dostępna {end.date()}")
    if end <= freeze:
        raise RuntimeError(f"Brak zakończonej sesji po {freeze.date()}")
    days = nyse().sessions_in_range(freeze + pd.Timedelta(days=1), end)
    if days.empty:
        raise RuntimeError("Brak zakończonej sesji XNYS")
    # Wymagany komplet dla benchmarku i FX. Bez przenoszenia wczorajszej ceny.
    spy = _prices(u.get("bench"), days, "SPY")
    fx = _prices(u.get("fx"), days, "USD/PLN")
    missing_latest = []
    coverage = np.zeros(len(days), dtype=int)
    for sym in current:
        df = u["data"].get(sym)
        if df is None:
            missing_latest.append(sym)
            continue
        block = df.reindex(days)[["open", "high", "low", "close", "volume", "scale"]]
        valid = (np.isfinite(block) & (block > 0)).all(axis=1).to_numpy(dtype=int)
        if not valid[-1]:
            missing_latest.append(sym)
        coverage += valid
    missing = days[coverage < math.ceil(len(current) * share)]
    if len(missing):
        raise RuntimeError(f"Niepełne dane S&P 500 na {missing[0].date()}. Wymagane {share:.0%}.")
    quality = dict(expected=str(expected.date()), session=str(days[-1].date()),
                   current=days[-1] == expected, online=online, members=len(current),
                   missing=missing_latest, covered=int(coverage[-1]), minimum=int(coverage.min()),
                   spy=float(spy.iloc[-1]), usd_pln=float(fx.iloc[-1]))
    return days, spy, fx, quality
