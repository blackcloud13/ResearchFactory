from __future__ import annotations
import numpy as np
import pandas as pd
from factory.data import yahoo, fred, estimates, cftc
from . import valuation, aggressive, cot


def _prices(cfg, refresh):
    """Latest Yahoo close per index plus the close on each estimate date. Falls back to prices recorded
    in the estimates file when Yahoo is unreachable (e.g. a network that blocks it)."""
    tick = {k: c["ticker"] for k, c in cfg["indices"].items()}
    try:
        px = yahoo.prices(list(tick.values()), start=cfg.get("positioning", {}).get("start", "2020-01-01"), refresh=refresh).rename(columns={v: k for k, v in tick.items()})
        return px, "Yahoo Finance"
    except Exception as e:  # noqa: BLE001
        return None, f"estimates file (Yahoo unavailable: {type(e).__name__})"


def _close(px, est_df, key, date=None):
    if px is not None and key in px:
        s = px[key].dropna()
        s = s[s.index <= pd.Timestamp(date)] if date else s
        if len(s):
            return float(s.iloc[-1]), str(s.index[-1].date())
    d = est_df[(est_df["index"] == key) & (est_df.metric == "price")]
    if date:
        d = d[d.as_of <= pd.Timestamp(date)]
    return (float(d.value.iloc[-1]), str(d.as_of.iloc[-1].date())) if len(d) else (None, None)


def run(cfg: dict, refresh: bool = False):
    est_df = estimates.load()
    px, price_src = _prices(cfg, refresh)
    rc = cfg["rates"]
    fr = fred.series([rc["real"], rc["nominal"], cfg["profits"]["series"], cfg["profits"]["gdp"]], refresh=refresh)
    ry_s, ny_s = fr[rc["real"]].dropna(), fr[rc["nominal"]].dropna()
    ry, ny = float(ry_s.iloc[-1]), float(ny_s.iloc[-1])

    results = {"inputs": {"real_yield": ry, "real_yield_date": str(ry_s.index[-1].date()),
                          "nominal_yield": ny, "nominal_yield_date": str(ny_s.index[-1].date()),
                          "real_yield_pctile": float((ry_s[ry_s.index >= rc["history_start"]] <= ry).mean()),
                          "price_source": price_src},
               "indices": {}, "guesses": []}
    sc = cfg["scenarios"]
    for key, ic in cfg["indices"].items():
        vk = ic["valued_as"]
        est = estimates.snapshot(est_df, vk)
        if "fwd_pe" not in est:
            continue
        price, pdate = _close(px, est_df, key)
        eps_date = est["fwd_pe"]["as_of"]
        # roll the valued index's P/E forward by its own price move since the estimate date
        ref_price = estimates.price_on(est_df, vk, eps_date) or _close(px, est_df, vk, eps_date)[0]
        pe_now = valuation.current_pe(est, _close(px, est_df, vk)[0], ref_price)
        r = {"name": ic["name"], "valued_as": vk, "price": price, "price_date": pdate, "fwd_pe_now": pe_now,
             "fwd_pe_source": est["fwd_pe"]["source"], "fwd_pe_as_of": eps_date, "fwd_eps": (price / pe_now) if price and vk == key else None,
             "implied_erp": 100 / pe_now - ry,
             "scenarios": valuation.scenarios(vk, pe_now, price, ry, sc),
             "erp_grid": valuation.erp_grid(pe_now, price, ry, cfg["erp_grid"], sc["pe_rel"][vk]["base"]),
             "reverse_dcf": valuation.reverse_dcf(pe_now, ny, cfg["reverse_dcf"]),
             "history": {k: est[k]["value"] for k in est if k.startswith("fwd_pe_") and k != "fwd_pe"}}
        if "horizon" in cfg:
            r["horizon"] = valuation.twelve_month(vk, r["scenarios"], price, cfg["horizon"], sc["weights"])
        if est["fwd_pe"]["guess"]:
            results["guesses"].append(f"{ic['name']}: forward P/E {est['fwd_pe']['value']} is an assumption ({est['fwd_pe']['note']})")
        if vk != key:
            results["guesses"].append(f"{ic['name']} is valued with {vk}'s multiple")
        results["indices"][key] = r

    hist = aggressive.profit_history(fr[cfg["profits"]["series"]], fr[cfg["profits"]["gdp"]])
    spx = estimates.snapshot(est_df, "SPX")
    ts = aggressive.tests(spx, hist, cfg["profits"]["thresholds"])
    results["aggressive"] = {"tests": ts, "verdict": aggressive.verdict(ts),
                             "estimates_as_of": max(e["as_of"] for e in spx.values()),
                             "eps_growth_cy1": spx.get("eps_growth_cy1", {}).get("value"),
                             "eps_growth_cy2": spx.get("eps_growth_cy2", {}).get("value")}
    results["analysts"] = {k: spx[k]["value"] for k in ("eps_cy1_dollars", "eps_cy2_dollars", "eps_overestimate_avg_25y",
                           "eps_overestimate_avg_ex_crises", "target_12m", "target_overestimate_avg_20y") if k in spx}
    if "target_12m" in spx:
        t = spx["target_12m"]["value"]
        bias = spx.get("target_overestimate_avg_20y", {}).get("value", 0)
        p0 = results["indices"]["SPX"]["price"]
        results["analysts"]["target_return"] = t / p0 - 1
        results["analysts"]["target_return_bias_adj"] = t * (1 - bias) / p0 - 1

    charts = {}
    if "positioning" in cfg and px is not None:
        pc = cfg["positioning"]
        results["positioning"], charts["positioning"] = {}, {}
        for key, code in pc["codes"].items():
            try:
                tff = cftc.tff(code, pc["report"], pc["start"], refresh=refresh)
            except Exception as e:  # noqa: BLE001
                results["positioning"][key] = {"error": f"{type(e).__name__}: {e}"}
                continue
            res, ch = cot.overlay(tff, px[key], pc)
            res["code"] = code
            results["positioning"][key], charts["positioning"][key] = res, ch
            if key in results["indices"]:
                results["indices"][key]["crowding"] = res["label"]

    results["sources"] = sorted({r.source for r in est_df.itertuples() if r.source.startswith("http")}
                                | ({"https://publicreporting.cftc.gov/resource/gpe5-46if"} if "positioning" in results else set()))

    rw = ry_s[ry_s.index >= rc["history_start"]].resample("W-FRI").last().dropna()
    sh = hist["share"]
    g2 = hist["g2"]
    bins = np.arange(-0.6, 1.01, 0.1)
    counts, edges = np.histogram(g2.clip(bins[0], bins[-1] - 1e-9), bins=bins)
    charts |= {"real_yield": {"dates": [str(d.date()) for d in rw.index], "values": rw.round(3).tolist()},
              "profit_share": {"dates": [str(d.date()) for d in sh.index], "values": (sh * 100).round(3).tolist()},
              "g2_hist": {"edges": edges.round(2).tolist(), "counts": counts.tolist()}}
    return results, charts
