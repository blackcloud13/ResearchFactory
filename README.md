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
    cache.py     CSV cache with max age; falls back to stale cache if a download fails
  stats/
    timeseries.py  z-scores, detrending, ADF, half-life, Engle-Granger, Johansen, bucketed forward returns, OLS (HAC)
  studies/
    relative_value/   Dow vs S&P vs Nasdaq: ratios, cointegration, rates model, factor decomposition
      core.py  rates.py  factors.py  study.py  report.html
  cli.py
configs/         one YAML per study run
tests/
```

## Studies

| Study | Config | What it does |
|---|---|---|
| relative_value | `configs/relative_value.yaml` | Index ratio trends, dislocations and cointegration since 1994; real-yield and financial-conditions model (FRED); Fama-French factor attribution (Ken French). |

Planned: fair value of the Dow, S&P 500 and Nasdaq from fundamentals and projected earnings ("Fair Value Monster").

## Adding things

- **A data source:** add `factory/data/<source>.py` with plain functions that return DataFrames indexed by date and wrap downloads in `cache.cached(...)`. Note the hosts it needs in the module docstring.
- **A study:** add `factory/studies/<name>/` with `run(cfg, refresh) -> (results: dict, charts: dict)` and an optional `report.html`, then a config in `configs/` with `study: <name>`.
- **Shared statistics** go in `factory/stats/`, with a test in `tests/`.

## Network hosts needed

query1.finance.yahoo.com, query2.finance.yahoo.com, fc.yahoo.com, fred.stlouisfed.org, mba.tuck.dartmouth.edu.

## Known limits

- FRED's ICE BofA credit spread series only carry about 3 years of history.
- Ken French files are updated monthly, roughly two months behind.
- The narrative findings in each report are written by hand; re-read them after a run with new data.
