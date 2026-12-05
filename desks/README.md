# Desks

Four desks share one data layer (`factory/data`), one stats library (`factory/stats`), one backtester (`factory/backtest`) and one registry (`registry.yaml`). Each desk answers one standing question and publishes one regular output.

| Desk | Question | Output | Studies today |
|---|---|---|---|
| [economics](economics.md) | Where are we in the cycle, and which past periods look most like now? | Monthly "State of the Cycle" report | fair_value |
| [macro_quant](macro_quant.md) | What can be traded at a one-week-plus horizon, given the regime? | Weekly signal sheet and paper portfolio | relative_value |
| [industry](industry.md) | Which technology shifts are on the steep part of their S-curve, and where are the bottlenecks? | Monthly theme memo | none yet |
| [moonshots](moonshots.md) | Which small names have the traits that historically preceded 10x to 100x moves? | Quarterly watchlist and basket | none yet |

## Rules of the firm

1. No new repos. A new idea is a line in `registry.yaml` with status `proposed`.
2. One active desk, and one `running` hypothesis per desk (`tests/test_registry.py` enforces this).
3. Every hypothesis states its test, threshold and time box before it starts.
4. Every session ends with one dated line in `journals/<id>.md`.
5. Findings before features: no new infrastructure unless a named hypothesis is blocked without it.
6. Friday, 30 minutes: read the week's journal lines, update the registry, pick next week's one deliverable.
7. A kill is a result. Write the verdict and move on.

See open work with `python -m factory hypotheses`.
