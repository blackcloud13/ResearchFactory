# Notes for Claude

- This repo is a research factory: keep data loading in `factory/data/`, reusable statistics in `factory/stats/`, and study logic in `factory/studies/<name>/`. Never fetch data inside a study module directly.
- Studies return plain dicts; `factory/cli.py` cleans and writes them as JSON. Keys starting with `_` are dropped from output.
- Reports are static HTML that fetch `results.json` and `chart.json`. Bind numbers with `data-k="path|to|value"` and a `data-f` formatter rather than typing numbers into the HTML.
- After a run with new data, re-read the "What the numbers say" text in the report and update any sentence the new numbers contradict.
- Mark guesses and modelling choices in the report's "Guesses and choices" box.
- Run `pytest` after changing `factory/stats/` or a data parser.
