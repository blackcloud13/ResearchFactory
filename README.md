# Research factory

A growing set of trading research studies built on shared data loaders and statistics.
Each study is a Python package that a YAML config drives, and each run writes a results file, chart data and an HTML report.

## Quick start

```bash
pip install -r requirements.txt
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
    cache.py     CSV cache with max age; falls back to stale cache if a download fails
  stats/
    timeseries.py  z-scores, detrending, ADF, half-life, Engle-Granger, Johansen, bucketed forward returns, OLS (HAC)
    valuation.py   fair P/E from real yield + ERP, implied ERP, Gordon growth, percentiles, traffic lights
  studies/
    relative_value/   Dow vs S&P vs Nasdaq: ratios, cointegration, rates model, factor decomposition
      core.py  rates.py  factors.py  study.py  report.html
    fair_value/       Fair Value Monster: fair value from real yields, ERP and consensus EPS; earnings aggressiveness tests
      valuation.py  aggressive.py  study.py  report.html
  cli.py
configs/         one YAML per study run
tests/
```

## Studies

| Study | Config | What it does |
|---|---|---|
| relative_value | `configs/relative_value.yaml` | Index ratio trends, dislocations and cointegration since 1994; real-yield and financial-conditions model (FRED); Fama-French factor attribution (Ken French). |
| fair_value | `configs/fair_value.yaml` | "Fair Value Monster": bear/base/bull fair value for the S&P 500, Nasdaq and Dow from the 10-year real yield, an equity risk premium and consensus forward EPS; a reverse DCF; and seven tests of whether consensus earnings are aggressive against corporate profit history (FRED). |

### Updating consensus estimates

There is no free API for index-level consensus EPS. `data/estimates/consensus.csv` holds one row per figure (`as_of, index, metric, value, source, note`), copied from FactSet's free weekly Earnings Insight and similar pages. Append new rows each week rather than editing old ones, so the file keeps a history of estimate revisions. A row whose source is `assumption` is a guess and is listed in the report's "Guesses and choices" box; the Dow forward P/E is one today.

## Adding things

- **A data source:** add `factory/data/<source>.py` with plain functions that return DataFrames indexed by date and wrap downloads in `cache.cached(...)`. Note the hosts it needs in the module docstring.
- **A study:** add `factory/studies/<name>/` with `run(cfg, refresh) -> (results: dict, charts: dict)` and an optional `report.html`, then a config in `configs/` with `study: <name>`.
- **Shared statistics** go in `factory/stats/`, with a test in `tests/`.

## Network hosts needed

query1.finance.yahoo.com, query2.finance.yahoo.com, fc.yahoo.com, fred.stlouisfed.org, mba.tuck.dartmouth.edu.

## Known limits

- fair_value: the Dow forward P/E is a placeholder guess, and the Nasdaq-100 P/E comes from free trackers. A paid estimates feed (LSEG I/B/E/S, FactSet) would fix both.
- FRED's ICE BofA credit spread series only carry about 3 years of history.
- Ken French files are updated monthly, roughly two months behind.
- The narrative findings in each report are written by hand; re-read them after a run with new data.
