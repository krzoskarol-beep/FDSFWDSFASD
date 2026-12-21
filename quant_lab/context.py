"""Wspólny kontekst rynkowy liczony raz dla wszystkich strategii (jeden strumień danych, rozdz. 23).

Zawiera panel cen oraz pochodne: Crash Risk, ryzyko manipulacji, Opportunity Score, reżim makro,
sentyment wiadomości. Wszystkie serie są przyczynowe: wartość w t zależy wyłącznie od danych do t.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import detectors as det
from . import indicators as ind
from . import macro as mac
from .config import SECTOR


@dataclass
class Ctx:
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame
    taker_buy: pd.DataFrame
    present: pd.DataFrame
    crash: pd.Series
    crash_components: dict
    crash_missing: list
    manip: pd.DataFrame
    manip_flags: dict
    opp: pd.DataFrame
    opp_components: dict
    opp_weights: dict
    opp_missing: dict
    regime: pd.Series                    # -1 defensywny … +1 risk-on (liczbowo)
    regime_label: pd.Series
    news: pd.DataFrame
    macro_px: pd.DataFrame | None = None
    cache: dict = field(default_factory=dict)

    @property
    def index(self) -> pd.Index:
        return self.close.index

    @property
    def symbols(self) -> list[str]:
        return list(self.close.columns)

    def truncate(self, end_pos: int) -> "Ctx":
        """Kontekst obcięty do pozycji end_pos (test przyczynowości: dopisanie przyszłości nic nie zmienia)."""
        sl = lambda x: x.iloc[:end_pos] if hasattr(x, "iloc") else x  # noqa: E731
        return Ctx(**{k: (sl(v) if isinstance(v, (pd.DataFrame, pd.Series)) else
                          ({kk: sl(vv) for kk, vv in v.items()} if isinstance(v, dict) and k in
                           ("crash_components", "manip_flags", "opp_components") else v))
                      for k, v in self.__dict__.items() if k != "cache"})


def build(panel: dict[str, pd.DataFrame], macro_daily: dict[str, pd.Series] | None = None,
          stable: dict[str, pd.Series] | None = None, news: pd.DataFrame | None = None,
          live: tuple[dict, dict] | None = None) -> Ctx:
    """`live` = (składniki Opportunity, składniki Crash Risk) z live_signals.components, już wyrównane
    do siatki godzinowej według chwili, w której informacja była znana."""
    o, h, l, c, v = (panel[k] for k in ("open", "high", "low", "close", "volume"))
    tb = panel.get("taker_buy")
    if tb is None:
        tb = pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    o = o.fillna(c)
    h = h.fillna(c)
    l = l.fillna(c)
    v = v.fillna(0.0)
    def to_h(s: pd.Series) -> pd.Series:
        # Świeca znana dopiero po zamknięciu: dzienna od ts+1 dzień, godzinowa od ts+1 h (bez wycieku).
        s = s.sort_index()
        step = int(np.median(np.diff(s.index.to_numpy()))) if len(s) > 2 else 86400
        known = s.set_axis(s.index + (86400 if step >= 86400 else 3600) - 3600)
        return known.reindex(c.index, method="ffill")
    macro_h = {k: to_h(s) for k, s in (macro_daily or {}).items() if len(s)}
    stable_h = {k: to_h(s) for k, s in (stable or {}).items() if len(s)}
    live_opp, live_crash = live or ({}, {})
    cc = det.crash_components(c, h, l, v, macro=macro_h or None, stable=stable_h or None, extra=live_crash or None)
    crash, missing = det.crash_score(cc)
    flags = det.manipulation_flags(o, h, l, c, v)
    manip = det.manipulation_score(flags)
    comp = det.opportunity_components(c, v, tb, SECTOR, extra={k: x.reindex(index=c.index, columns=c.columns)
                                                                for k, x in live_opp.items()} or None)
    opp, weights, opp_missing = det.opportunity_score(comp)
    # reżim: krypto momentum + makro (jeżeli dostępne), dostępne godzinowo przez ffill danych dziennych
    mom = np.log(c).diff(24 * 7).mean(axis=1)
    z = (mom - mom.rolling(24 * 90, min_periods=24 * 20).mean()) / mom.rolling(24 * 90, min_periods=24 * 20).std()
    app = z
    if macro_h:
        mpx = pd.DataFrame(macro_h)
        for k in ("BTC", "ETH"):
            if k in c:
                mpx[k] = c[k]
        mapp = mac.risk_appetite(mpx, n=24 * 20, z_n=24 * 250)
        if mapp.notna().any():
            app = 0.5 * z.fillna(0) + 0.5 * mapp.fillna(0)
    reg_num = app.clip(-3, 3) / 3
    reg_label = mac.regime(app, crash=crash)
    reg_num = reg_num.where(reg_label != "defensive", -1.0)
    nws = news if news is not None else pd.DataFrame(0.0, index=c.index, columns=c.columns)
    ctx = Ctx(o, h, l, c, v, tb, panel.get("present", c.notna()), crash, cc, missing, manip, flags, opp, comp,
               weights, opp_missing, reg_num.fillna(0.0), reg_label, nws.reindex(c.index).fillna(0.0),
               pd.DataFrame(macro_h) if macro_h else None)
    ctx.cache["inputs"] = (panel, macro_daily, stable, news, live)
    return ctx


def rebuild_truncated(ctx: Ctx, k: int) -> Ctx:
    """Kontekst policzony od nowa wyłącznie z danych do pozycji k (pełny test braku wycieku)."""
    panel, macro_daily, stable, news, live = ctx.cache["inputs"]
    end = ctx.index[k - 1]
    p2 = {f: v.loc[:end] for f, v in panel.items()}
    m2 = {s: v[v.index <= end] for s, v in (macro_daily or {}).items()}
    s2 = {s: v[v.index <= end] for s, v in (stable or {}).items()}
    n2 = news.loc[:end] if news is not None else None
    l2 = None if live is None else tuple({kk: x.loc[:end] for kk, x in part.items()} for part in live)
    return build(p2, m2, s2, n2, l2)


def vol_scaled(ctx: Ctx, n: int = 72) -> pd.DataFrame:
    if ("vol", n) not in ctx.cache:
        ctx.cache[("vol", n)] = ind.vol(ctx.close, n)
    return ctx.cache[("vol", n)]
