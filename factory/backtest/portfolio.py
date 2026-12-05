"""Portfolio construction and volatility targeting, ported from HedgeOne (portfolio/construction.py, sizing.py).

Change from HedgeOne: `VolTargetSizer` takes `ppy` (365 for crypto, 252 otherwise) instead of always 252.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from factory.backtest.risk import cap_clusters


class VolTargetSizer:
    """Scale raw weights so the portfolio's recent realised vol hits `target_vol * risk_multiplier`,
    within [min_gross, max_gross] gross leverage."""

    def __init__(self, target_vol: float = 0.10, lookback: int = 60, max_gross: float = 2.0,
                 min_gross: float = 0.0, ppy: int = 252) -> None:
        self.target_vol, self.lookback, self.ppy = target_vol, lookback, ppy
        self.max_gross, self.min_gross = max_gross, min_gross

    def vol(self, weights: pd.Series, prices: pd.DataFrame) -> float | None:
        cols = [c for c in weights.index if c in prices.columns]
        sub = prices[cols].iloc[-self.lookback - 1:] if cols else prices.iloc[:0]
        if len(sub) < 10:
            return None
        w = weights.reindex(cols).fillna(0).to_numpy()
        w = w / (np.abs(w).sum() or 1.0)
        cov = sub.pct_change().dropna().cov().to_numpy() * self.ppy
        return float(np.sqrt(max(float(w @ cov @ w), 0.0)))

    def scale(self, weights: pd.Series, prices: pd.DataFrame, risk_multiplier: float = 1.0) -> pd.Series:
        if weights.empty or weights.abs().sum() == 0:
            return weights
        mult = max(0.0, min(1.0, risk_multiplier))
        v = self.vol(weights, prices)
        if not v:
            return weights * mult
        out = weights * (self.target_vol * mult / v)
        gross = out.abs().sum()
        if gross > self.max_gross:
            out *= self.max_gross / gross
        elif 0 < gross < self.min_gross:
            out *= self.min_gross / gross
        return out


@dataclass
class ConstructionConfig:
    long_quantile: float = 0.20      # top share of the ranked universe held long
    short_quantile: float = 0.20     # bottom share held short; 0 = long-only
    max_single_name: float = 0.15
    max_cluster: float = 0.30
    target_vol: float = 0.10
    rebalance_threshold: float = 0.02
    cluster_map: dict[str, str] = field(default_factory=dict)


class PortfolioConstructor:
    """Scores -> equal-weight long/short baskets -> single-name and cluster caps -> vol target."""

    def __init__(self, config: ConstructionConfig | None = None, sizer: VolTargetSizer | None = None) -> None:
        self.config = config or ConstructionConfig()
        self.sizer = sizer or VolTargetSizer(target_vol=self.config.target_vol)

    def construct(self, scores: pd.Series, prices: pd.DataFrame, risk_multiplier: float = 1.0,
                  current_weights: pd.Series | None = None) -> pd.Series:
        cfg = self.config
        scores = scores.dropna()
        if scores.empty:
            return pd.Series(dtype=float)
        n = len(scores)
        ranked = scores.sort_values(ascending=False).index
        longs = list(ranked[:max(1, round(n * cfg.long_quantile))])
        n_short = max(0, round(n * cfg.short_quantile))
        shorts = [s for s in ranked[-n_short:] if s not in longs] if n_short else []
        raw = pd.Series({**{s: 1 / len(longs) for s in longs}, **{s: -1 / len(shorts) for s in shorts}}, dtype=float)
        raw = raw.clip(-cfg.max_single_name, cfg.max_single_name)
        raw = cap_clusters(raw, cfg.cluster_map, cfg.max_cluster)
        out = self.sizer.scale(raw, prices, risk_multiplier)
        if current_weights is not None:
            dev = (out - current_weights.reindex(out.index, fill_value=0)).abs().max()
            if dev < cfg.rebalance_threshold:
                return current_weights
        return out
