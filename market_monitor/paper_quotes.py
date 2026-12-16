"""Two independent daily-bar sources. No orders or account access."""
from __future__ import annotations

import json
import math
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import pandas as pd


class Unavailable(ValueError):
    pass


FIELDS = ("open", "high", "low", "close")
MAX_BYTES = 16 * 1024 * 1024


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _request(day, key):
    endpoint = f"https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/{day.date()}?adjusted=true"
    req = Request(endpoint, headers={"Authorization": "Bearer " + key, "Accept": "application/json"})
    try:
        with build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context())).open(req, timeout=15) as res:
            raw = res.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Unavailable("Massive: odpowiedź przekracza limit formatu")
        result = json.loads(raw)
    except HTTPError as exc:
        if exc.code == 429:
            raise Unavailable("Massive: limit 429; próba odłożona") from None
        raise Unavailable(f"Massive: HTTP {exc.code}") from None
    except (OSError, URLError, ValueError) as exc:
        raise Unavailable(f"Massive: {type(exc).__name__}") from None
    return result


def _validate(data, symbols, days):
    for s in symbols:
        f = data.get(s)
        if f is None or not f.index.is_unique:
            raise Unavailable(f"brak jednoznacznych świec {s}")
        for day in days:
            if day not in f.index:
                raise Unavailable(f"brak {s} za {day.date()}")
            try:
                o, h, l, c = (float(f.at[day, field]) for field in FIELDS)
            except (KeyError, TypeError, ValueError):
                raise Unavailable(f"niepełna świeca {s} za {day.date()}") from None
            if not all(math.isfinite(v) and v > 0 for v in (o,h,l,c)) or not (l <= min(o,c) <= max(o,c) <= h):
                raise Unavailable(f"niepoprawna świeca {s} za {day.date()}")
    return data


def massive_daily(symbols, days, key, *, request=_request, pause=time.sleep):
    rows = {s: [] for s in symbols}
    for i, day in enumerate(sorted(set(days), reverse=True)):
        if i:
            pause(13)  # 5 calls/min on Basic; newest session first.
        payload = request(day, key)
        if not isinstance(payload, dict) or payload.get("status") != "OK" or not isinstance(payload.get("results"), list):
            raise Unavailable(f"Massive: brak danych dla {day.date()}")
        seen = set()
        for bar in payload["results"]:
            if not isinstance(bar, dict):
                continue
            sym = bar.get("T")
            if not isinstance(sym, str) or sym not in rows:
                continue
            if sym in seen:
                raise Unavailable(f"Massive: powtórzona świeca {sym}")
            seen.add(sym)
            try:
                ts = pd.to_datetime(int(bar["t"]), unit="ms", utc=True).tz_convert("America/New_York")
                if ts.date() != day.date():
                    raise Unavailable("Massive: świeca innej sesji")
                rows[sym].append([day, *(float(bar[k]) for k in ("o","h","l","c"))])
            except Unavailable:
                raise
            except (KeyError, TypeError, ValueError, OverflowError):
                raise Unavailable(f"Massive: nieprawidłowy format {sym}") from None
        if seen != set(symbols):
            raise Unavailable(f"Massive: niepełny zestaw za {day.date()}")
    return {s: pd.DataFrame(v, columns=("session", *FIELDS)).set_index("session").sort_index()
            for s, v in rows.items()}


def _reason(exc):
    if isinstance(exc, Unavailable):
        return str(exc)
    status = getattr(exc, "code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    if status == 429 or "429" in str(exc) or "ratelimit" in type(exc).__name__.lower():
        return "limit 429"
    return type(exc).__name__


def choose(symbols, days, primary, backup):
    """Never blend partial panels, forward-fill a quote, or emit secret-bearing errors."""
    days = tuple(sorted(set(days)))
    try:
        return _validate(primary(list(symbols), str(days[0].date())), symbols, days), "Yahoo"
    except Exception as exc:
        primary_reason = _reason(exc)
    if backup is None:
        raise Unavailable(f"Yahoo: {primary_reason}; Massive: brak klucza API") from None
    try:
        return _validate(backup(symbols, days), symbols, days), "Massive"
    except Exception as exc:
        raise Unavailable(f"Brak kompletu cen z obu źródeł. Yahoo: {primary_reason}; Massive: {_reason(exc)}") from None
