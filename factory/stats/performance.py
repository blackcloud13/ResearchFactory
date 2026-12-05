"""Performance statistics for daily strategy returns, shared by every desk.

Ported from HedgeOne (reporting/tearsheet.py) and triton2 (the run metrics), with two fixes:
- annualisation takes `periods_per_year`: 365 for crypto (trades every day), 252 for everything else.
  triton2 used 252 for crypto, which understated crypto Sharpe ratios by about 20%.
- Sharpe is mean / std of period returns (the standard definition). HedgeOne used CAGR / vol.

`deflated_sharpe` (Bailey and Lopez de Prado, 2014) asks whether the best of N tried strategies beats
what luck alone would give the best of N. Report it whenever more than one variant was tried.
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from scipy.stats import norm

EULER_GAMMA = 0.5772156649


def periods_per_year(symbol: str) -> int:
    """365 for crypto pairs quoted like 'BTC-USD', 252 for everything else (equities, indices, FX, futures)."""
    s = symbol.upper()
    return 365 if s.endswith(("-USD", "-USDT", "-EUR", "-BTC")) else 252


def max_drawdown(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1).min())


def sharpe(returns: pd.Series, ppy: int = 252) -> float:
    r = returns.dropna()
    sd = r.std(ddof=1)
    return float(r.mean() / sd * math.sqrt(ppy)) if len(r) > 1 and sd > 0 else float("nan")


def summary(returns: pd.Series, ppy: int = 252, weights: pd.DataFrame | pd.Series | None = None) -> dict:
    """Headline numbers for one return series. Returns a plain dict (JSON-ready)."""
    r = returns.dropna()
    if r.empty:
        raise ValueError("returns are empty after dropping NaN")
    wealth = (1 + r).cumprod()
    years = len(r) / ppy
    total = float(wealth.iloc[-1] - 1)
    cagr = float(wealth.iloc[-1] ** (1 / years) - 1) if wealth.iloc[-1] > 0 else -1.0
    vol = float(r.std(ddof=1) * math.sqrt(ppy))
    mdd = max_drawdown(wealth)
    wins, losses = r[r > 0], r[r < 0]
    out = {
        "total_return": total, "cagr": cagr, "vol": vol, "sharpe": sharpe(r, ppy),
        "max_drawdown": mdd, "calmar": cagr / abs(mdd) if mdd < 0 else float("nan"),
        "hit_rate": float(len(wins) / len(r)),
        "win_loss_ratio": float(abs(wins.mean() / losses.mean())) if len(wins) and len(losses) else float("nan"),
        "worst_10_days": [(str(i.date()) if hasattr(i, "date") else str(i), float(v)) for i, v in r.nsmallest(10).items()],
        "periods_per_year": ppy, "n_periods": len(r),
    }
    if weights is not None:
        w = weights.to_frame() if isinstance(weights, pd.Series) else weights
        g = w.abs().sum(axis=1)
        out["avg_gross_exposure"] = float(g.mean())
        out["days_in_market"] = float((g > 1e-12).mean())
        out["turnover_per_year"] = float(w.diff().abs().sum(axis=1).mean() * ppy)
    return out


def expected_max_sharpe(n_trials: int, sharpe_std: float) -> float:
    """Sharpe the best of `n_trials` independent strategies would show if every true Sharpe were zero."""
    if n_trials < 2:
        return 0.0
    return sharpe_std * ((1 - EULER_GAMMA) * norm.ppf(1 - 1 / n_trials)
                         + EULER_GAMMA * norm.ppf(1 - 1 / (n_trials * math.e)))


def deflated_sharpe(returns: pd.Series, n_trials: int, trial_sharpes_std: float, ppy: int = 252) -> dict:
    """Probability that the strategy's true Sharpe beats the best-of-N-by-luck benchmark.

    `trial_sharpes_std` is the standard deviation of the annualised Sharpe ratios across all variants tried.
    Returns the observed Sharpe, the luck benchmark (both annualised) and the probability (0..1).
    Read p > 0.95 as "survives the number of things you tried"."""
    r = returns.dropna()
    sr = r.mean() / r.std(ddof=1)                       # per period
    sr0 = expected_max_sharpe(n_trials, trial_sharpes_std) / math.sqrt(ppy)
    skew, kurt = float(r.skew()), float(r.kurt() + 3)
    denom = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr ** 2, 1e-12))
    p = float(norm.cdf((sr - sr0) * math.sqrt(len(r) - 1) / denom))
    return {"sharpe": float(sr * math.sqrt(ppy)), "luck_benchmark": float(sr0 * math.sqrt(ppy)),
            "probability": p, "n_trials": n_trials}
