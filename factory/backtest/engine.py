"""Target-weight backtester, one engine for every desk. Replaces triton2's three runners (h004 regime,
h006 buy-and-hold, h007 lead-lag) and HedgeOne's engine.

Timing: a target weight decided at the close of day t is traded at the OPEN of day t+1 when opens are given,
otherwise at the CLOSE of day t+1. It never earns the return of the bar it was decided on.

Accounting fixes over triton2:
- weights are rebalanced back to target every day, so a 100% short stays 100% short. triton2 held a fixed
  share count, so a losing short grew to many times the account (BNB H004 reached -374x).
- the account stops at zero (ruin). triton2 kept trading with negative equity, which produced the
  impossible -143% and -190% total returns in three runs.
- costs are charged on every rebalance, and borrow on shorts accrues per calendar period (`ppy`).
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from factory.stats import performance


@dataclass
class Costs:
    trade_bps: float = 5.0          # one-way, on traded notional (commission + spread + slippage)
    borrow_annual: float = 0.0      # annual cost of short exposure, e.g. 0.12 for crypto, 0.01 for index futures


@dataclass
class Result:
    returns: pd.Series
    equity: pd.Series
    weights: pd.DataFrame           # weight actually held over each day
    costs: pd.Series
    stats: dict = field(default_factory=dict)
    ruined: bool = False


def run(target: pd.DataFrame | pd.Series, close: pd.DataFrame | pd.Series, open_: pd.DataFrame | pd.Series | None = None,
        costs: Costs | None = None, ppy: int = 252, rebalance: str = "daily") -> Result:
    """Backtest `target` weights (rows = dates, columns = symbols; NaN = keep the last target).

    `rebalance`: 'daily' trades back to target every day; 'on_change' trades only when the target changes
    (weights drift in between, like triton2's runners).
    """
    as_frame = lambda x: x.to_frame() if isinstance(x, pd.Series) else x
    close = as_frame(close)
    if isinstance(target, pd.Series) and close.shape[1] == 1:
        target = target.rename(close.columns[0])            # a single-asset target needs no name
    if isinstance(open_, pd.Series) and close.shape[1] == 1:
        open_ = open_.rename(close.columns[0])
    target = as_frame(target)
    close = close.sort_index()
    target = target.reindex(close.index).reindex(columns=close.columns).ffill().fillna(0.0)
    costs = costs or Costs()
    cl = close.to_numpy(float)
    op = as_frame(open_).reindex(close.index)[close.columns].to_numpy(float) if open_ is not None else None
    tg = target.to_numpy(float)
    n, k = cl.shape
    held = np.zeros(k)
    rets, csts, w_hist = np.zeros(n), np.zeros(n), np.zeros((n, k))
    wealth, ruined = 1.0, False
    for d in range(1, n):
        if ruined:
            w_hist[d] = 0.0
            continue
        want = tg[d - 1]                                    # decided at the previous close
        if op is not None:
            gap = np.nan_to_num(op[d] / cl[d - 1] - 1)      # overnight, old weights
            r_gap = float(held @ gap)
            drift = held * (1 + gap) / (1 + r_gap) if 1 + r_gap > 0 else held
            new = want if (rebalance == "daily" or not np.allclose(want, tg[d - 2] if d > 1 else 0)) else drift
            cost = np.abs(new - drift).sum() * costs.trade_bps / 1e4
            intraday = np.nan_to_num(cl[d] / op[d] - 1)
            r = (1 + r_gap) * (1 - cost + float(new @ intraday)) - 1
            end_px = intraday
        else:
            day = np.nan_to_num(cl[d] / cl[d - 1] - 1)
            new = want if (rebalance == "daily" or not np.allclose(want, tg[d - 2] if d > 1 else 0)) else held
            cost = np.abs(new - held).sum() * costs.trade_bps / 1e4
            r = float(held @ day) - cost                    # trade at today's close: earns from tomorrow
            end_px = np.zeros(k)
            held_for_day = held
        borrow = np.clip(-new, 0, None).sum() * costs.borrow_annual / ppy
        r -= borrow
        w_hist[d] = new if op is not None else held_for_day
        rets[d], csts[d] = r, cost + borrow
        wealth *= 1 + r
        if wealth <= 0:
            rets[d] = -1.0 if wealth < 0 else r
            wealth, ruined = 0.0, True
            continue
        port = float(new @ end_px)
        held = new * (1 + end_px) / (1 + port) if op is not None else new
    idx = close.index
    returns = pd.Series(rets, idx, name="returns")
    res = Result(returns=returns, equity=(1 + returns).cumprod(), weights=pd.DataFrame(w_hist, idx, close.columns),
                 costs=pd.Series(csts, idx, name="costs"), ruined=ruined)
    res.stats = performance.summary(returns.iloc[1:], ppy, res.weights.iloc[1:])
    res.stats["ruined"] = ruined
    return res


def regime_target(regime: pd.Series, mapping: dict[str, float]) -> pd.Series:
    """Turn a regime label series into target weights, e.g. {'Bull': 1, 'Sideways': 0, 'Bear': -1}.
    Unlabelled days are flat."""
    return regime.map(mapping).fillna(0.0).astype(float)
