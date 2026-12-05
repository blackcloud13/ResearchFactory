# Global Long-Term Economics desk

**Question:** where are we in the cycle, and which past periods look most like now?

**Output:** a monthly "State of the Cycle" report, built as a study (`factory/studies/cycle/`, to come) and published from `outputs/`.

**Feeds:** the macro_quant desk (a regime label per month) and the industry desk (historical analogues of technology booms).

## What the report covers

- Growth and inflation quadrant (industrial production, payrolls, CPI, breakevens; FRED).
- Credit and liquidity: yield curve (T10Y2Y), real yields (DFII10), financial conditions (NFCI), credit spreads.
- Historical analogue finder: a monthly macro state vector back to the 1960s, and the months nearest to today with what markets did next (E001).
- Valuation: the existing `fair_value` study (Fair Value Monster).

## Hypotheses

E001, E002. See `python -m factory hypotheses --desk economics`.
