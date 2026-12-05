# Moonshots desk

**Question:** which small names have the traits that historically preceded 10x to 100x moves?

**Output:** a quarterly watchlist of 20 to 40 names and a small equal-stake basket with a fixed budget.

## The arithmetic

With equal stakes and losers at zero, lifting the hit rate from 1 in 100 to 2 in 100 turns break-even into +100%. But with 100 picks and a true 2% rate there is about a 40% chance of seeing 0 or 1 winners, which looks the same as 1%. Live results cannot confirm the edge for a decade, so every screen is proven on history first.

## Method

- Target **10x within 10 years**: common enough to measure. 100x then comes from holding the winners.
- First measure the base rate (M000): the share of all small caps that went 10x within 10 years, by start year.
- A screen (M001 to M005) earns a place only if its point-in-time hit rate is at least double the base rate.
- **Survivorship bias:** Yahoo has no delisted names, so a Yahoo-only backtest flatters every screen. Fundamentals for delisted firms come from SEC EDGAR (free XBRL company facts); prices for dead tickers need a paid or academic source.

## Basket rules

- Fixed budget (for example 5% of risk capital), equal small stakes, names added over time.
- Never average down on price alone; sell only when the thesis breaks, not on a drawdown.
- Crypto names in a separate sub-basket.

## Hypotheses

M000 to M005. See `python -m factory hypotheses --desk moonshots`.
