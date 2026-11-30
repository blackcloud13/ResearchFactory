"""Price-only analysis: performance, eras, ratio z-scores, stationarity, cointegration, signal test."""
from __future__ import annotations
import numpy as np
import pandas as pd
from factory.stats import timeseries as ts


def pname(p):
    return f"{p[0]}/{p[1]}"


def performance(px: pd.DataFrame, tr: pd.DataFrame) -> dict:
    yrs = (px.index[-1] - px.index[0]).days / 365.25
    r = np.log(px).diff()
    out = {}
    for k in px:
        dd = px[k] / px[k].cummax() - 1
        out[k] = {"cagr": (px[k].iloc[-1] / px[k].iloc[0]) ** (1 / yrs) - 1, "vol": r[k].std() * np.sqrt(252),
                  "maxdd": dd.min(), "maxdd_date": str(dd.idxmin().date()), "first": px[k].iloc[0], "last": px[k].iloc[-1]}
    tr = tr.dropna()
    tyrs = (tr.index[-1] - tr.index[0]).days / 365.25
    tr_out = {"start": str(tr.index[0].date()),
              "cagr": {k: (tr[k].iloc[-1] / tr[k].iloc[0]) ** (1 / tyrs) - 1 for k in tr}}
    return out, tr_out


def eras(px: pd.DataFrame, era_cfg) -> list:
    out = []
    for name, s, e in era_cfg:
        seg = px.loc[s:e]
        label = f"{name}, {pd.Timestamp(s):%b %Y} to {(pd.Timestamp(e) if e else px.index[-1]):%b %Y}"
        out.append([label] + [seg[k].iloc[-1] / seg[k].iloc[0] - 1 for k in px])
    return out


def ratios(lp: pd.DataFrame, pairs, zw, roll_years) -> tuple[dict, dict]:
    res, series = {}, {}
    for p in pairs:
        n = pname(p)
        lr = lp[p[0]] - lp[p[1]]
        resid, slope = ts.detrend(lr)
        z1, z3 = (ts.zscore(lr, w) for w in zw)
        roll = ts.rolling_engle_granger(lp[p[0]], lp[p[1]], roll_years)
        res[n] = {"last": np.exp(lr.iloc[-1]), "pctile": (lr < lr.iloc[-1]).mean(), "z1y": z1.iloc[-1], "z3y": z3.iloc[-1],
                  "z_trend": (resid.iloc[-1] - resid.mean()) / resid.std(), "trend_pa": slope * 252,
                  "adf_p": ts.adf_p(lr), "adf_trend_p": ts.adf_p(resid), "half_life": ts.half_life(resid),
                  "max": np.exp(lr.max()), "max_date": str(lr.idxmax().date()),
                  "min": np.exp(lr.min()), "min_date": str(lr.idxmin().date()),
                  "dotcom_peak": np.exp(lr.loc["1999":"2001"].max()) if len(lr.loc["1999":"2001"]) else None,
                  "dotcom_peak_date": str(lr.loc["1999":"2001"].idxmax().date()) if len(lr.loc["1999":"2001"]) else None,
                  "eg_p": ts.engle_granger(lp[p[0]], lp[p[1]])["p"],
                  "eg_roll_share": float(np.mean([q < 0.05 for _, q in roll])),
                  "eg_last5y": ts.engle_granger(lp[p[0]].iloc[-1260:], lp[p[1]].iloc[-1260:])}
        r = lp.diff()
        series[n] = {"lr": lr, "z1y": z1, "corr": r[p[0]].rolling(252).corr(r[p[1]]), "eg_roll": roll}
    return res, series


def johansen_all(lp: pd.DataFrame) -> dict:
    cols = [c for c in ["DJI", "SPX", "IXIC"] if c in lp]
    return {"const": ts.johansen(lp[cols], 0), "trend": ts.johansen(lp[cols], 1)}


def signal(series: dict, cfg) -> dict:
    out = {}
    for p in cfg["pairs"]:
        n = pname(p)
        out[n] = {str(h): ts.forward_by_bucket(series[n]["z1y"], series[n]["lr"], h) for h in cfg["horizons"]}
    return out
