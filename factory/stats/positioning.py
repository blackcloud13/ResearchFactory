"""Futures positioning statistics (e.g. CFTC COT): how stretched a group's net position is, and whether
stretched positioning has preceded unusual forward returns. Inputs are weekly Series indexed by the date
the figures became public (no look-ahead); positions are net as a share of open interest (fractions)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import timeseries as ts


def snapshot(net_oi: pd.Series, window: int = 156, change_weeks: int = 13) -> dict:
    """Latest reading of a net-position series: level, rolling z-score over `window` weeks, percentile
    in the full history and in the trailing window, and the change over `change_weeks`."""
    s = net_oi.dropna()
    z = ts.zscore(s, window)
    last = float(s.iloc[-1])
    return {"date": str(s.index[-1].date()), "net_oi": last, "z": float(z.iloc[-1]),
            "pctile_all": float((s <= last).mean()), "pctile_window": float((s.iloc[-window:] <= last).mean()),
            "change": float(last - s.iloc[-1 - change_weeks]) if len(s) > change_weeks else float("nan"),
            "since": str(s.index[0].date())}


def label(z: float, crowded: float = 1.5, light: float = -1.5) -> str:
    """Words for a positioning z-score."""
    if not np.isfinite(z):
        return "n/a"
    return "crowded long" if z >= crowded else "stretched long" if z >= 1 else \
        "light" if z <= light else "underweight" if z <= -1 else "neutral"


def forward_test(z: pd.Series, price: pd.Series, horizon: int = 52,
                 bins=(-np.inf, -1.5, -0.5, 0.5, 1.5, np.inf),
                 labels=("< -1.5", "-1.5 to -0.5", "-0.5 to 0.5", "0.5 to 1.5", "> 1.5")) -> dict:
    """Do positioning z-scores precede different forward returns? Weekly z and weekly closes on the same
    index. Returns forward log returns over `horizon` weeks by z bucket (mean, share positive, count;
    windows overlap) and a slope of forward return on z with Newey-West errors (lags = horizon)."""
    lp = np.log(price.dropna())
    fwd = lp.shift(-horizon) - lp
    df = pd.DataFrame({"z": z, "f": fwd}).dropna()
    if len(df) < horizon + 10:
        return {"n": len(df), "buckets": {}, "slope": None}
    cut = pd.cut(df.z, list(bins), labels=list(labels))
    g = df.groupby(cut, observed=True).f
    buckets = {str(k): {"mean": float(np.expm1(v.mean())), "pos": float((v > 0).mean()), "n": int(len(v))} for k, v in g}
    reg = ts.ols(df.f, df[["z"]], maxlags=horizon)
    return {"n": int(len(df)), "independent_obs": int(len(df) // horizon), "horizon_weeks": horizon,
            "uncond_mean": float(np.expm1(df.f.mean())), "uncond_pos": float((df.f > 0).mean()),
            "buckets": buckets, "slope": reg["params"]["z"], "t": reg["t"]["z"], "r2": reg["r2"],
            "start": str(df.index[0].date()), "end": str(df.index[-1].date())}
