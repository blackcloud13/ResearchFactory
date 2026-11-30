"""Style-factor decomposition (Ken French daily factors). The daily return spread between two indices
is regressed on Mkt-RF, SMB, HML, RMW, CMA and Mom. Attribution splits a window's cumulative spread into
factor contributions plus a residual ("alpha"). The cumulative residual is the factor-neutral spread,
tested for mean reversion the same way as the raw ratio."""
from __future__ import annotations
import numpy as np
import pandas as pd
from factory.stats import timeseries as ts
from .core import pname

FACTORS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]


def _window(df, s, e):
    if s and str(s).startswith("-"):
        return df.iloc[int(s):]
    return df.loc[s:e]


def run(px: pd.DataFrame, fac: pd.DataFrame, cfg) -> tuple[dict, dict]:
    r = px.pct_change()
    res, charts = {}, {}
    for p in cfg["pairs"]:
        n = pname(p)
        spread = (r[p[0]] - r[p[1]]).rename("spread")
        d = pd.concat([spread, fac[FACTORS]], axis=1).dropna()
        full = ts.ols(d.spread, d[FACTORS])
        m = full.pop("_model")
        resid_cum = (m.resid + m.params["const"]).cumsum()   # factor-neutral cumulative spread
        rz = ts.zscore(resid_cum, 252)
        attrib = {}
        for name, s, e in cfg["attribution_windows"]:
            seg = _window(d, s, e)
            fit = ts.ols(seg.spread, seg[FACTORS])
            fit.pop("_model")
            contrib = {k: fit["params"][k] * seg[k].sum() for k in FACTORS}
            contrib["Residual"] = seg.spread.sum() - sum(contrib.values())
            attrib[name] = {"start": str(seg.index[0].date()), "end": str(seg.index[-1].date()),
                            "total": float(seg.spread.sum()), "contrib": contrib, "r2": fit["r2"],
                            "loadings": {k: fit["params"][k] for k in FACTORS}}
        roll = {}
        for k in ["Mkt-RF", "HML", "Mom", "RMW"]:
            roll[k] = d.spread.rolling(cfg["rolling_days"]).cov(d[k]) / d[k].rolling(cfg["rolling_days"]).var()
        res[n] = {"full": {"loadings": {k: full["params"][k] for k in FACTORS}, "t": {k: full["t"][k] for k in FACTORS},
                           "alpha_pa": full["params"]["const"] * 252, "alpha_t": full["t"]["const"], "r2": full["r2"]},
                  "attribution": attrib,
                  "neutral_spread": {"adf_p": ts.adf_p(resid_cum), "adf_trend_p": ts.adf_p(ts.detrend(resid_cum)[0]),
                                     "half_life": ts.half_life(ts.detrend(resid_cum)[0]), "z1y_now": float(rz.iloc[-1]),
                                     "signal_252": ts.forward_by_bucket(rz, resid_cum, 252)},
                  "as_of": str(d.index[-1].date())}
        wk = resid_cum.resample("W-FRI").last()
        charts[n] = {"dates": [str(x.date()) for x in wk.index], "neutral_cum": wk.round(4).tolist(),
                     "raw_cum": d.spread.cumsum().resample("W-FRI").last().round(4).tolist(),
                     "rolling": {k: [None if not np.isfinite(v) else round(float(v), 3) for v in s.resample("W-FRI").last()]
                                 for k, s in roll.items()}}
    return res, charts
