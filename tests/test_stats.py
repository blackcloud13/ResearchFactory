import numpy as np
import pandas as pd
from factory.stats import timeseries as ts


def _ar1(phi, n=3000, seed=0):
    rng = np.random.default_rng(seed)
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + rng.normal()
    return pd.Series(x, index=pd.bdate_range("2000-01-03", periods=n))


def test_half_life_matches_ar1():
    phi = 0.98  # true half-life = ln(0.5)/ln(0.98) ~ 34.3
    hl = ts.half_life(_ar1(phi))
    assert 25 < hl < 45


def test_adf_separates_random_walk_from_stationary():
    rw = _ar1(1.0, seed=1)
    assert ts.adf_p(rw) > 0.05
    assert ts.adf_p(_ar1(0.9, seed=2)) < 0.01


def test_engle_granger_finds_planted_relation():
    x = _ar1(1.0, seed=3)
    y = 0.7 * x + _ar1(0.9, seed=4)
    r = ts.engle_granger(y, x)
    assert r["p"] < 0.01 and abs(r["hedge"] - 0.7) < 0.05


def test_french_parser():
    from factory.data.french import _parse
    txt = "note line\n\n,Mkt-RF,SMB\n20260101,  1.00, -0.50\n20260102,  0.10, 0.20\n\nAnnual Factors\n,Mkt-RF,SMB\n2025, 10, 2\n"
    df = _parse(txt)
    assert list(df.columns) == ["Mkt-RF", "SMB"] and len(df) == 2 and abs(df.iloc[0, 0] - 0.01) < 1e-12
