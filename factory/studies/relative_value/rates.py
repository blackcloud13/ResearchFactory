"""Rates model of the index ratios (FRED). Weekly data. Two views:
1. Sensitivity: weekly change in log ratio regressed on weekly change in the 10y real yield (pp).
2. Level model: log ratio = a + b*time + c*real yield; the residual is a rates-adjusted dislocation."""
from __future__ import annotations
import numpy as np
import pandas as pd
import statsmodels.api as sm
from factory.stats import timeseries as ts
from .core import pname


def run(lp: pd.DataFrame, fred: pd.DataFrame, cfg) -> tuple[dict, dict]:
    w = lp.resample("W-FRI").last()
    f = fred.resample("W-FRI").last()
    res, charts = {}, {}
    for p in cfg["pairs"]:
        n = pname(p)
        lr = (w[p[0]] - w[p[1]]).rename("lr")
        d = pd.concat([lr, f], axis=1).dropna(subset=["lr", "DFII10"])
        dd = d.diff().dropna(subset=["lr", "DFII10"])
        sens = {"full": ts.ols(dd.lr, dd[["DFII10"]])}
        for s, e in cfg["subperiods"]:
            seg = dd.loc[s:e]
            sens[f"{s} to {e or 'now'}"] = ts.ols(seg.lr, seg[["DFII10"]])
        sens_nom = ts.ols(dd.lr, dd[["DGS10"]])
        multi = ts.ols(dd.lr, dd[["DFII10", "T10YIE", "T10Y2Y", "NFCI"]].dropna())
        roll = dd.lr.rolling(cfg["rolling_weeks"]).cov(dd.DFII10) / dd.DFII10.rolling(cfg["rolling_weeks"]).var()
        # level model
        X = pd.DataFrame({"t": np.arange(len(d)) / 52.0, "DFII10": d.DFII10.values}, index=d.index)
        m = sm.OLS(d.lr, sm.add_constant(X)).fit()
        resid = m.resid
        trend_only = sm.OLS(d.lr, sm.add_constant(X[["t"]])).fit()
        res[n] = {
            "beta_per_pp": {k: v["params"]["DFII10"] for k, v in sens.items()},
            "t_stat": {k: v["t"]["DFII10"] for k, v in sens.items()},
            "r2": {k: v["r2"] for k, v in sens.items()},
            "beta_nominal_10y_full": sens_nom["params"]["DGS10"], "r2_nominal_10y_full": sens_nom["r2"],
            "multi": {"params": multi["params"], "t": multi["t"], "r2": multi["r2"]},
            "level_model": {"trend_pa": float(m.params["t"]), "real_yield_coef": float(m.params["DFII10"]),
                            "r2": float(m.rsquared), "r2_trend_only": float(trend_only.rsquared),
                            "adf_resid_p": ts.adf_p(resid), "half_life_weeks": ts.half_life(resid),
                            "resid_z_now": float((resid.iloc[-1] - resid.mean()) / resid.std()),
                            "gap_pct_now": float(np.exp(resid.iloc[-1]) - 1),
                            "fitted_now": float(np.exp(m.fittedvalues.iloc[-1])), "actual_now": float(np.exp(d.lr.iloc[-1]))},
            "rolling_beta_last": float(roll.dropna().iloc[-1]),
            "rolling_beta_range": [float(roll.min()), float(roll.max())],
            "real_yield_now": float(d.DFII10.iloc[-1]), "as_of": str(d.index[-1].date()),
        }
        charts[n] = {"dates": [str(x.date()) for x in d.index], "actual": np.exp(d.lr).round(4).tolist(),
                     "fitted": np.exp(m.fittedvalues).round(4).tolist(), "real_yield": d.DFII10.round(3).tolist(),
                     "rolling_beta": [None if not np.isfinite(v) else round(float(v), 4) for v in roll.reindex(d.index)]}
    return res, charts
