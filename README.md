# Research factory

The one home for all trading research: four desks (economics, macro quant, industry revolution, moonshots) sharing one data layer, one stats library, one backtester and one hypothesis registry. See [desks/README.md](desks/README.md) for what each desk does and the rules that keep work finishing.

Each study is a Python package that a YAML config drives, and each run writes a results file, chart data and an HTML report. Every idea is a line in [registry.yaml](registry.yaml) and ends promoted, killed or parked; working notes go in [journals/](journals/).

This repo absorbs triton2 (regime detector, backtesting, hypothesis registry) and HedgeOne (portfolio sizing, risk controls, tearsheet). What triton2's 28 runs showed: [journals/triton2_lessons.md](journals/triton2_lessons.md).

## Quick start

```bash
pip install -r requirements.txt
python -m factory hypotheses                              # open hypotheses by desk (--all, --desk moonshots)
python -m factory list                                    # configs available
python -m factory run configs/relative_value.yaml         # run a study
python -m factory run configs/relative_value.yaml --refresh   # re-download data
pytest                                                    # stats and parser tests
```

Output goes to `outputs/<study>/<date>/`: `results.json` (every number), `chart.json` (series for charts) and `index.html` (the report, which reads both files; serve the folder with `python -m http.server` to view it).

## Layout

```
factory/
  data/          one module per source, all cached to .cache/ (override with FACTORY_CACHE)
    yahoo.py     index and ETF prices (yfinance)
    fred.py      FRED series via the public CSV endpoint, no API key
    french.py    Ken French factor library (daily FF5 + momentum)
    estimates.py consensus EPS snapshots kept by hand in data/estimates/consensus.csv (no network)
    cftc.py      CFTC Commitments of Traders, Traders in Financial Futures (weekly futures positioning by trader type, since 2006)
    cache.py     CSV cache with max age; falls back to stale cache if a download fails
  stats/
    timeseries.py  z-scores, detrending, ADF, half-life, Engle-Granger, Johansen, bucketed forward returns, OLS (HAC)
    valuation.py   fair P/E from real yield + ERP, implied ERP, Gordon growth, percentiles, traffic lights
    regimes.py     causal (no look-ahead) Gaussian HMM regimes, walk-forward refits (from triton2)
    positioning.py positioning z-scores, percentiles, crowding labels, forward returns by positioning bucket (HAC)
    performance.py Sharpe, CAGR, drawdown, summary stats; deflated Sharpe; 365-day annualisation for crypto
  backtest/
    engine.py      target weights -> returns: next-bar execution, daily rebalance, costs, borrow, stops at zero
    portfolio.py   long/short baskets and volatility targeting (from HedgeOne)
    risk.py        single-name and cluster caps, net-zero, kill switch (from HedgeOne)
  studies/
    relative_value/   Dow vs S&P vs Nasdaq: ratios, cointegration, rates model, factor decomposition
      core.py  rates.py  factors.py  study.py  report.html
    fair_value/       Fair Value Monster: fair value from real yields, ERP and consensus EPS; earnings aggressiveness tests
      valuation.py  aggressive.py  cot.py  study.py  report.html
  cli.py
configs/         one YAML per study run (each names its desk)
registry.yaml    every hypothesis on every desk, with its test and verdict
desks/           one charter per desk: question, output, method
journals/        one file per hypothesis, one dated line per session
scripts/         one-off scripts (triton2_rerun.py)
tests/
```

## Studies

| Study | Config | What it does |
|---|---|---|
| relative_value | `configs/relative_value.yaml` | Index ratio trends, dislocations and cointegration since 1994; real-yield and financial-conditions model (FRED); Fama-French factor attribution (Ken French). |
| fair_value | `configs/fair_value.yaml` | "Fair Value Monster" (v2): bear/base/bull fair value today and in 12 months for the S&P 500, Nasdaq-100 and Dow from the 10-year real yield, an equity risk premium and consensus forward EPS; a reverse DCF; seven tests of whether consensus earnings are aggressive (FRED); analysts' historical forecast errors; and CFTC futures positioning as a crowding overlay. |

### Updating consensus estimates

There is no free API for index-level consensus EPS. `data/estimates/consensus.csv` holds one row per figure (`as_of, index, metric, value, source, note`), copied from FactSet's free weekly Earnings Insight and similar pages. Append new rows each week rather than editing old ones, so the file keeps a history of estimate revisions. A row whose source is `assumption` is a guess and is listed in the report's "Guesses and choices" box; the Dow forward P/E is one today.

## Adding things

- **A data source:** add `factory/data/<source>.py` with plain functions that return DataFrames indexed by date and wrap downloads in `cache.cached(...)`. Note the hosts it needs in the module docstring.
- **A study:** add `factory/studies/<name>/` with `run(cfg, refresh) -> (results: dict, charts: dict)` and an optional `report.html`, then a config in `configs/` with `study: <name>`.
- **Shared statistics** go in `factory/stats/`, with a test in `tests/`.
- **A hypothesis:** add it to `registry.yaml` with its desk, test and stopping rule before starting. Only one may be `running` per desk.
- **A backtest:** build a target-weight frame and call `factory.backtest.engine.run(target, close, open_, Costs(...), ppy)`. Use `performance.periods_per_year(symbol)` for `ppy`, and report `performance.deflated_sharpe` when more than one variant was tried.

## Network hosts needed

query1.finance.yahoo.com, query2.finance.yahoo.com, fc.yahoo.com, fred.stlouisfed.org, mba.tuck.dartmouth.edu, publicreporting.cftc.gov.

## Known limits

- fair_value: the Dow forward P/E is a placeholder guess, and the Nasdaq-100 P/E comes from free trackers. A paid estimates feed (LSEG I/B/E/S, FactSet) would fix both.
- CFTC TFF history starts June 2006; with a 3-year z-score window, positioning tests start in 2009.
- FRED's ICE BofA credit spread series only carry about 3 years of history.
- Ken French files are updated monthly, roughly two months behind.
- The narrative findings in each report are written by hand; re-read them after a run with new data.
