"""Reusable time-series tests used across studies. All functions take pandas Series of log prices
(or log ratios) and return plain dicts/floats so results serialize straight to JSON."""
from __future__ import annotations
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, coint
from statsmodels.tsa.vector_ar.vecm import coint_johansen


def zscore(s: pd.Series, window: int) -> pd.Series:
    return (s - s.rolling(window).mean()) / s.rolling(window).std()


def detrend(s: pd.Series) -> tuple[pd.Series, float]:
    """Residual from a straight-line fit; returns (residual, slope per observation)."""
    t = np.arange(len(s))
    b = np.polyfit(t, s.values, 1)
    return s - np.polyval(b, t), float(b[0])


def adf_p(s: pd.Series) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        return float(adfuller(s.dropna(), autolag="AIC")[1])


def half_life(s: pd.Series) -> float:
    """Half-life (in observations) of mean reversion from an AR(1) fit on levels. inf if not reverting."""
    s = s.dropna()
    d = s.diff().dropna()
    lag = s.shift(1).loc[d.index]
    beta = np.polyfit(lag.values, d.values, 1)[0]
    return float(-np.log(2) / beta) if beta < 0 else float("inf")


def engle_granger(y: pd.Series, x: pd.Series, trend: str = "c") -> dict:
    """EG cointegration test plus OLS hedge ratio and current residual z-score."""
    df = pd.concat([y, x], axis=1).dropna()
    p = float(coint(df.iloc[:, 0], df.iloc[:, 1], trend=trend)[1])
    m = sm.OLS(df.iloc[:, 0], sm.add_constant(df.iloc[:, 1])).fit()
    res = m.resid
    return {"p": p, "hedge": float(m.params.iloc[1]), "resid_z": float((res.iloc[-1] - res.mean()) / res.std()),
            "half_life": half_life(res)}


def rolling_engle_granger(y: pd.Series, x: pd.Series, years: int = 5, freq: str = "QE") -> list[tuple[str, float]]:
    out = []
    for end in pd.date_range(y.index[0] + pd.DateOffset(years=years), y.index[-1], freq=freq):
        seg = pd.concat([y, x], axis=1).loc[end - pd.DateOffset(years=years):end].dropna()
        out.append((str(end.date()), float(coint(seg.iloc[:, 0], seg.iloc[:, 1])[1])))
    return out


def johansen(df: pd.DataFrame, det_order: int = 0, k_ar_diff: int = 1) -> dict:
    j = coint_johansen(df.dropna(), det_order, k_ar_diff)
    rank = int((j.lr1 > j.cvt[:, 1]).cumprod().sum())
    return {"trace": j.lr1.round(2).tolist(), "cv95": j.cvt[:, 1].round(2).tolist(), "rank": rank}


def forward_by_bucket(signal: pd.Series, target: pd.Series, horizon: int,
                      bins=(-np.inf, -2, -1, 1, 2, np.inf), labels=("<-2", "-2..-1", "-1..1", "1..2", ">2")) -> dict:
    """Mean forward change of `target` over `horizon` obs, grouped by `signal` bucket. Windows overlap."""
    fwd = target.shift(-horizon) - target
    df = pd.DataFrame({"s": signal, "f": fwd}).dropna()
    g = df.groupby(pd.cut(df.s, list(bins), labels=list(labels)), observed=True).f.agg(["mean", "count"])
    return {str(k): {"mean": float(v["mean"]), "n": int(v["count"])} for k, v in g.iterrows()}


def ols(y: pd.Series, X: pd.DataFrame, maxlags: int = 5) -> dict:
    """OLS with HAC (Newey-West) errors; set maxlags to at least the overlap when y is an overlapping forward return."""
    df = pd.concat([y, X], axis=1).dropna()
    m = sm.OLS(df.iloc[:, 0], sm.add_constant(df.iloc[:, 1:])).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags})
    return {"params": {k: float(v) for k, v in m.params.items()},
            "t": {k: float(v) for k, v in m.tvalues.items()}, "r2": float(m.rsquared), "n": int(m.nobs),
            "_model": m}
