import numpy as np
import pandas as pd
import pytest
from market_monitor.diversified_trend import ASSETS, CASH, simulate, targets, study

def prices():
    idx = pd.bdate_range("2018-01-01", periods=500)
    return pd.DataFrame({s:100*np.exp(np.arange(len(idx))*(0.0005 if i%2 else -0.0003))
                         for i,s in enumerate(ASSETS+(CASH,))},index=idx)

def test_prefix_invariance():
    c=prices()
    a=simulate(c,c)
    b=simulate(c.iloc[:400],c.iloc[:400])
    pd.testing.assert_frame_equal(a.loc[b.index],b)

def test_exposure_and_costs():
    c=prices()
    w=targets(c)
    assert np.allclose(w.sum(axis=1),1)
    assert (w>=0).all().all()
    assert simulate(c,c,30).equity.iloc[-1] < simulate(c,c,0).equity.iloc[-1]
    assert study(c,c)["status"]=="RESEARCH_ONLY"

def test_missing_data_fails_closed():
    c=prices()
    c.iloc[300,0]=np.nan
    with pytest.raises(ValueError):
        simulate(c,c)
