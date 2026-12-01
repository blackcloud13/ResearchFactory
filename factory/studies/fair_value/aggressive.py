"""Are consensus earnings aggressive? Compares consensus growth and margins with history.
Long-run history comes from FRED corporate profits after tax (CP), a proxy for index EPS."""
from __future__ import annotations
import pandas as pd
from factory.stats import valuation as v


def profit_history(cp: pd.Series, gdp: pd.Series) -> dict:
    cp, gdp = cp.dropna(), gdp.dropna()
    g1 = cp.pct_change(4).dropna()            # year-on-year, quarterly obs
    g2 = cp.pct_change(8).dropna()            # two-year
    share = (cp / gdp).dropna()
    return {"g1": g1, "g2": g2, "share": share}


def _test(name, now, norm, status, detail):
    return {"test": name, "now": now, "norm": norm, "status": status, "detail": detail}


def tests(est: dict, hist: dict, th: dict) -> list[dict]:
    val = lambda k: est[k]["value"] if k in est else None
    out = []
    g1, g2 = val("eps_growth_cy1"), val("eps_growth_cy2")
    if g2 is not None:
        p = v.percentile(g2, hist["g1"])
        out.append(_test("Next-year EPS growth", g2, float(hist["g1"].median()), v.rag(p, *th["one_year_growth_pctile"]),
                         {"pctile": p, "basis": "year-on-year corporate profit growth since 1947"}))
    if g1 is not None and g2 is not None:
        two = v.compound([g1, g2])
        p = v.percentile(two, hist["g2"])
        out.append(_test("Two-year EPS growth", two, float(hist["g2"].median()), v.rag(p, *th["two_year_growth_pctile"]),
                         {"pctile": p, "basis": "two-year corporate profit growth since 1947"}))
    if val("net_margin") is not None and val("net_margin_avg_5y"):
        m = max(val("net_margin"), val("net_margin_record") or 0)
        rel = val("net_margin") / val("net_margin_avg_5y") - 1
        out.append(_test("S&P 500 net margin", val("net_margin"), val("net_margin_avg_5y"), v.rag(rel, *th["margin_vs_5y"]),
                         {"vs_5y": rel, "record": m}))
    share = hist["share"]
    p = v.percentile(float(share.iloc[-1]), share)
    out.append(_test("Corporate profits / GDP", float(share.iloc[-1]), float(share.median()),
                     v.rag(p, *th["profit_share_pctile"]), {"pctile": p, "as_of": str(share.index[-1].date())}))
    if val("rev_growth_cy2") is not None and val("rev_growth_avg_10y"):
        ratio = val("rev_growth_cy2") / val("rev_growth_avg_10y")
        out.append(_test("Revenue growth", val("rev_growth_cy2"), val("rev_growth_avg_10y"), v.rag(ratio, *th["revenue_vs_10y"]),
                         {"ratio_to_10y": ratio, "cy1": val("rev_growth_cy1")}))
    if val("it_net_margin") is not None and val("it_net_margin_avg_5y"):
        rel = val("it_net_margin") / val("it_net_margin_avg_5y") - 1
        out.append(_test("Tech sector margin", val("it_net_margin"), val("it_net_margin_avg_5y"), v.rag(rel, *th["it_margin_vs_5y"]),
                         {"vs_5y": rel}))
    if val("guidance_positive_share") is not None and val("guidance_positive_share_avg_5y"):
        better = val("guidance_positive_share") >= val("guidance_positive_share_avg_5y")
        beat = (val("beat_rate") or 0) >= (val("beat_rate_avg_5y") or 1)
        out.append(_test("Guidance and beats", val("guidance_positive_share"), val("guidance_positive_share_avg_5y"),
                         "green" if better and beat else "amber" if better or beat else "red",
                         {"beat_rate": val("beat_rate"), "beat_rate_avg_5y": val("beat_rate_avg_5y")}))
    return out


def verdict(ts: list[dict]) -> dict:
    n = {s: sum(t["status"] == s for t in ts) for s in ("red", "amber", "green")}
    share = n["red"] / max(len(ts), 1)
    label = "aggressive" if share >= 0.5 else "moderately aggressive" if n["red"] + n["amber"] / 2 >= len(ts) / 3 else "reasonable"
    return {"label": label, "counts": n, "total": len(ts)}
