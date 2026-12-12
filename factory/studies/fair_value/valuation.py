"""Scenario fair values. Works in multiples so an index can be valued without its own EPS in dollars:
fair value / price = effective fair P/E on consensus EPS / current forward P/E."""
from __future__ import annotations
from factory.stats import valuation as v


def current_pe(est: dict, price_now: float | None, price_at_est: float | None) -> float:
    """Forward P/E today: the estimate's P/E rolled forward by the price move since its date
    (EPS assumed unchanged since then)."""
    pe = est["fwd_pe"]["value"]
    if price_now and price_at_est:
        pe *= price_now / price_at_est
    return pe


def scenarios(key: str, pe_now: float, price: float | None, real_yield: float, sc: dict) -> dict:
    out, wsum = {}, 0.0
    for case, erp in sc["erp"].items():
        spx_pe = v.fair_pe(real_yield, erp)
        pe_fair = spx_pe * sc["pe_rel"][key][case]
        eff = pe_fair * (1 + sc["eps_adj"][key][case])       # fair price per $ of today's consensus EPS
        gap = eff / pe_now - 1
        out[case] = {"erp": erp, "fair_pe": pe_fair, "eps_adj": sc["eps_adj"][key][case], "effective_pe": eff,
                     "gap": gap, "value": price * (1 + gap) if price else None}
        wsum += sc["weights"][case] * gap
    out["weighted_gap"] = wsum
    out["weighted_value"] = price * (1 + wsum) if price else None
    # value if consensus EPS is taken as given, base ERP and base relative multiple
    eff0 = v.fair_pe(real_yield, sc["erp"]["base"]) * sc["pe_rel"][key]["base"]
    out["consensus_as_given"] = {"gap": eff0 / pe_now - 1, "value": price * eff0 / pe_now if price else None}
    return out


def erp_grid(pe_now: float, price: float | None, real_yield: float, grid: list[float], rel: float = 1.0) -> list[dict]:
    rows = []
    for e in grid:
        pe = v.fair_pe(real_yield, e) * rel
        rows.append({"erp": e, "fair_pe": pe, "gap": pe / pe_now - 1, "value": price * pe / pe_now if price else None})
    return rows


def reverse_dcf(pe_now: float, nominal: float, cfg: dict) -> dict:
    r = nominal + cfg["erp"]
    return {"cost_of_equity": r, "payout": cfg["payout"], "erp": cfg["erp"],
            "implied_growth": v.gordon_implied_growth(pe_now, cfg["payout"], r)}


def twelve_month(key: str, scen: dict, price: float | None, hz: dict, weights: dict) -> dict:
    """Value in `hz['months']` months per scenario: today's effective fair P/E (fair multiple on adjusted
    consensus EPS) times a year's growth in forward EPS, plus the dividend yield for total return.
    Assumes the real yield and ERP stay where each scenario puts them."""
    out, wsum = {}, 0.0
    dy = hz["dividend_yield"][key]
    for case in ("bear", "base", "bull"):
        g = hz["growth_12m"][key][case]
        price_ret = (1 + scen[case]["gap"]) * (1 + g) - 1
        out[case] = {"growth": g, "price_return": price_ret, "total_return": price_ret + dy,
                     "value": price * (1 + price_ret) if price else None}
        wsum += weights[case] * price_ret
    out["weighted"] = {"price_return": wsum, "total_return": wsum + dy, "value": price * (1 + wsum) if price else None}
    out["dividend_yield"] = dy
    out["months"] = hz["months"]
    return out
