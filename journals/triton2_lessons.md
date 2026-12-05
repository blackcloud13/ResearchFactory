# What triton2 taught us (June to October 2026)

**Verdict: no timing strategy in triton2 beat buy-and-hold.** After fixing the backtester and charging realistic costs, 1 of 14 regime-timing runs beat buy-and-hold on its own asset (GBP/USD, Sharpe 0.17 vs 0.07, which is noise). The "best strategy, Sharpe 1.03" was the buy-and-hold benchmark on BNB.

Reproduce: `python scripts/triton2_rerun.py /path/to/triton2` (reads the run files triton2 saved; no download).

## The numbers, re-run

Every latest run per hypothesis and asset, 2020 to 2025. "Fixed" = `factory.backtest.engine`: positions rebalanced to target daily, account stops at zero, 5 bp costs one way (triton2 used 1 bp), short borrow 12% a year for crypto and 2% otherwise, 365-day annualisation for crypto.

| Asset | Hypothesis | Sharpe (triton2) | Sharpe (fixed) | Total return (triton2) | Total return (fixed) | Max drawdown |
|---|---|---:|---:|---:|---:|---:|
| BNB-USD | H004 regime | -0.36 | -1.31 | -100% | -100% | -100% |
| BNB-USD | H005 regime+ | 0.38 | 0.26 | +90% | -7% | -79% |
| BNB-USD | H006 buy-and-hold | 1.02 | **1.23** | +6187% | +6199% | -71% |
| BTC-USD | H004 regime | 0.39 | 0.31 | +94% | +24% | -64% |
| BTC-USD | H005 regime+ | -0.39 | -0.55 | -89% | -90% | -94% |
| BTC-USD | H006 buy-and-hold | 0.83 | **0.99** | +1116% | +1114% | -77% |
| ETH-USD | H004 regime | 0.47 | 0.52 | +161% | +121% | -78% |
| ETH-USD | H005 regime+ | 0.43 | 0.43 | +118% | +56% | -79% |
| ETH-USD | H006 buy-and-hold | 0.87 | **1.05** | +2189% | +2167% | -79% |
| EURUSD=X | H004 regime | -0.54 | -0.55 | -13% | -13% | -17% |
| EURUSD=X | H005 regime+ | -0.30 | 0.00 | -12% | -1% | -10% |
| EURUSD=X | H006 buy-and-hold | 0.14 | **0.14** | +5% | +5% | -22% |
| GBPUSD=X | H004 regime | -1.20 | -1.02 | -34% | -29% | -31% |
| GBPUSD=X | H005 regime+ | 0.05 | **0.17** | +1% | +6% | -11% |
| GBPUSD=X | H006 buy-and-hold | 0.07 | 0.07 | +2% | +2% | -25% |
| ^DJI | H004 regime | 0.14 | 0.11 | +6% | +4% | -27% |
| ^DJI | H005 regime+ | -0.29 | -0.25 | -17% | -16% | -29% |
| ^DJI | H006 buy-and-hold | 0.52 | **0.53** | +68% | +68% | -37% |
| ^FTSE | H004 regime | -0.60 | -0.59 | -23% | -21% | -21% |
| ^FTSE | H005 regime+ | -0.35 | -0.36 | -19% | -19% | -39% |
| ^FTSE | H006 buy-and-hold | 0.35 | **0.35** | +32% | +31% | -35% |
| VIX -> CL=F | H007 lead-lag | 0.27 | 0.32 | -190% | -12% | -92% |
| VIX -> GC=F | H007 lead-lag | -0.33 | -1.34 | -35% | -77% | -80% |
| VIX -> SPY | H007 lead-lag | 0.37 | -0.79 | +39% | -67% | -69% |
| VIX -> ^DJI | H007 lead-lag | 0.32 | -0.99 | +31% | -73% | -74% |

## Five lessons

1. **Buy-and-hold is the bar, and it was never cleared.** Over 2020 to 2025 BTC, ETH and BNB went up 12x to 63x. A strategy that is flat or short a third of the time gives most of that up. Any timing idea starts by beating H006 on the same asset.
2. **The backtester had a leverage bug.** triton2's runners bought a fixed share count and never rebalanced, so a losing short grew without limit (BNB H004 reached -374x leverage) and the account kept trading below zero. That produced the impossible -143%, -100% and -190% returns: 3 of the 28 distinct runs were invalid. The new engine rebalances to target daily and stops at zero; `tests/test_engine.py` checks both.
3. **Costs and timing decide fast strategies.** H007 (VIX to SPY) trades 265 times a year. With triton2's settings (trade at the same close, no costs) it shows Sharpe 0.32. Charging 5 bp takes it to -0.33; trading one day later takes it to -0.16. A daily signal needs an edge larger than its costs, and this one had none.
4. **21 timing runs is a lot of chances to get lucky.** With 21 distinct timing variants tried, the best should show a Sharpe of about 1.17 by luck alone. The best timing run (H004 on ETH, 0.52) has a 5% probability of beating luck (deflated Sharpe, `factory.stats.performance.deflated_sharpe`). Report this number whenever more than one variant was tried.
5. **What to keep.** The causal regime detector is sound (no look-ahead; `tests/test_regimes.py` proves the labels do not change when future data is added). Its job now is to be one input across many assets (hypothesis Q001), not a stand-alone timer on one.

## Process lessons

- Results were never turned into a verdict, so the question stayed open for four months. Every hypothesis in `registry.yaml` now ends promoted, killed or parked.
- 33 runs were saved but only 28 were distinct (H004 BTC at 10% sizing ran three times; three H007 pairs ran twice). Fix the settings in the registry before running, then run once.
- Annualising crypto with 252 days understated crypto Sharpe ratios by about 20%. `periods_per_year()` now picks 365 for crypto.
