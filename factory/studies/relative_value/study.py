from __future__ import annotations
import numpy as np
import pandas as pd
from factory.data import yahoo, fred, french
from . import core, rates, factors


def _wk(s: pd.Series, nd=4):
    return [None if not np.isfinite(v) else round(float(v), nd) for v in s.resample("W-FRI").last()]


def run(cfg: dict, refresh: bool = False):
    idx = cfg["indices"]
    raw = yahoo.prices(list(idx.values()), start="1990-01-01", refresh=refresh)
    px = raw.rename(columns={v: k for k, v in idx.items()})[list(idx)].dropna()
    px = px[px.index >= cfg["start"]]
    trp = cfg["total_return_proxies"]
    tr = yahoo.prices(list(trp.values()), start="1990-01-01", field="Adj Close", refresh=refresh)
    tr = tr[tr.index >= cfg["start"]]
    lp = np.log(px)

    results = {"data": {"start": str(px.index[0].date()), "end": str(px.index[-1].date()), "days": len(px)}}
    results["performance"], results["total_return"] = core.performance(px, tr)
    results["eras"] = core.eras(px[["DJI", "SPX", "IXIC", "NDX"]], cfg["eras"])
    results["ratios"], series = core.ratios(lp, cfg["pairs"], cfg["zscore_windows"], cfg["rolling_coint_years"])
    results["johansen"] = core.johansen_all(lp)
    results["signal"] = core.signal(series, cfg["signal"])

    fr = fred.series(cfg["rates"]["fred"], refresh=refresh)
    results["rates"], rate_charts = rates.run(lp, fr, cfg["rates"])

    fac = french.factors_daily(refresh=refresh)
    results["factors"], fac_charts = factors.run(px, fac, cfg["factors"])

    w = px.resample("W-FRI").last()
    charts = {"dates": [str(d.date()) for d in w.index],
              "norm": {k: (w[k] / w[k].iloc[0] * 100).round(2).tolist() for k in w},
              "dd": {k: (w[k] / w[k].cummax() - 1).round(4).tolist() for k in w},
              "ratio": {n: _wk(np.exp(s["lr"]), 5) for n, s in series.items()},
              "z1y": {n: _wk(s["z1y"], 3) for n, s in series.items()},
              "corr": {n: _wk(s["corr"], 3) for n, s in series.items()},
              "eg_roll": {n: s["eg_roll"] for n, s in series.items()},
              "rates": rate_charts, "factors": fac_charts}
    return results, charts
