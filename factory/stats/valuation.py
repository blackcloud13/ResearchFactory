"""Valuation arithmetic shared by studies. Yields and premia are in percent (4.94 means 4.94%);
growth rates and payout ratios are fractions (0.05 means 5%)."""
from __future__ import annotations
import numpy as np
import pandas as pd


def fair_pe(real_yield: float, erp: float) -> float:
    """Forward P/E at which the forward earnings yield equals real yield + equity risk premium."""
    ey = real_yield + erp
    if ey <= 0:
        raise ValueError("real yield + ERP must be positive")
    return 100.0 / ey


def implied_erp(fwd_pe: float, real_yield: float) -> float:
    """Equity risk premium the market prices: forward earnings yield minus the real yield, in percent."""
    return 100.0 / fwd_pe - real_yield


def gordon_implied_growth(fwd_pe: float, payout: float, cost_of_equity: float) -> float:
    """Perpetual growth g solving P/E = payout / (r - g); r in percent, result a fraction."""
    return cost_of_equity / 100.0 - payout / fwd_pe


def gordon_pe(payout: float, cost_of_equity: float, growth: float) -> float:
    r = cost_of_equity / 100.0
    if r <= growth:
        raise ValueError("cost of equity must exceed growth")
    return payout / (r - growth)


def compound(growths) -> float:
    """Total growth over consecutive periods: (1+g1)(1+g2)... - 1."""
    return float(np.prod([1 + g for g in growths]) - 1)


def percentile(value: float, history: pd.Series) -> float:
    """Share of historical observations at or below `value` (0..1)."""
    h = pd.Series(history).dropna()
    return float((h <= value).mean()) if len(h) else float("nan")


def rag(value: float, amber: float, red: float, higher_is_worse: bool = True) -> str:
    """Traffic-light a reading against two thresholds: 'green', 'amber' or 'red'."""
    v, a, r = (value, amber, red) if higher_is_worse else (-value, -amber, -red)
    return "red" if v >= r else "amber" if v >= a else "green"
