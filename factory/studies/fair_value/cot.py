"""Positioning overlay from CFTC COT (Traders in Financial Futures). Lines weekly positions up with weekly
index closes on the date they were published, then measures how stretched each trader group is and
whether stretched buy-side positioning has preceded weak or strong 12-month index returns."""
from __future__ import annotations
import pandas as pd
from factory.stats import positioning as pos, timeseries as ts


def signals(tff: pd.DataFrame) -> pd.DataFrame:
    """Net % of open interest by group, re-indexed to the Friday each report was released."""
    d = pd.DataFrame({"asset_mgr": tff["asset_mgr_net_oi"], "lev_money": tff["lev_money_net_oi"],
                      "dealer": tff["dealer_net_oi"], "nonrept": tff["nonrept_net_oi"]})
    d["buy_side"] = d["asset_mgr"] + d["lev_money"]
    d.index = pd.DatetimeIndex(tff["released"]).normalize()
    return d


def weekly_close(close: pd.Series) -> pd.Series:
    """Friday closes (last trading day of each week), labelled by the Friday."""
    return close.dropna().resample("W-FRI").last().dropna()


def overlay(tff: pd.DataFrame, close: pd.Series, pc: dict) -> tuple[dict, dict]:
    sig = signals(tff)
    wk = weekly_close(close)
    sig = sig.reindex(wk.index, method="ffill", limit=1)   # report released on Friday counts from that Friday's close
    groups = {}
    for g in pc["groups"]:
        s = sig[g].dropna()
        snap = pos.snapshot(s, pc["window_weeks"])
        snap["label"] = pos.label(snap["z"], pc["crowded_z"], -pc["crowded_z"])
        z = ts.zscore(s, pc["window_weeks"])
        snap["forward"] = pos.forward_test(z, wk, pc["horizon_weeks"])
        groups[g] = snap
    zb = ts.zscore(sig["buy_side"].dropna(), pc["window_weeks"])
    last = tff.iloc[-1]
    res = {"report_date": str(tff.index[-1].date()), "released": str(pd.Timestamp(last["released"]).date()),
           "market": str(last["market"]), "open_interest": float(last["open_interest"]), "groups": groups,
           "label": groups["buy_side"]["label"], "z": groups["buy_side"]["z"]}
    keep = sig.index >= sig["buy_side"].first_valid_index()
    chart = {"dates": [str(d.date()) for d in sig.index[keep]],
             **{g: (sig[g][keep] * 100).round(2).tolist() for g in ("asset_mgr", "lev_money", "buy_side")},
             "z": zb.reindex(sig.index[keep]).round(3).tolist()}
    return res, chart
