# Global Macro Quantitative Trading desk

**Question:** what can be traded at a one-week-plus horizon, given the regime?

**Output:** a weekly signal sheet and a paper portfolio.

## How this desk works

- Start from what has decades of evidence: diversified time-series trend and carry across about 20 liquid assets (index, rates, FX and commodity futures proxies, BTC and ETH), vol-targeted with `factory.backtest.portfolio.VolTargetSizer`.
- The economics desk's regime is an input across many assets (Q001), not a stand-alone timer on one. triton2 showed single-asset regime timing loses to buy-and-hold (`journals/triton2_lessons.md`).
- Backtests use `factory.backtest.engine.run`: next-bar execution, costs of 5 to 10 bp one way, borrow on shorts, `periods_per_year` 365 for crypto.
- Report the deflated Sharpe (`factory.stats.performance.deflated_sharpe`) with the number of variants tried.
- Every timing idea must beat buy-and-hold (H006) on the same assets.

## Studies

`relative_value` (Dow vs S&P vs Nasdaq ratios and cointegration).

## Hypotheses

Q001, Q002 open; H001 to H007 closed (from triton2). See `python -m factory hypotheses --desk macro_quant --all`.
