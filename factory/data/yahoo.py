"""Yahoo Finance daily prices via yfinance. Hosts needed: query1/query2.finance.yahoo.com, fc.yahoo.com."""
from __future__ import annotations
import pandas as pd
from .cache import cached


def prices(tickers: list[str], start: str = "1990-01-01", field: str = "Close", refresh: bool = False) -> pd.DataFrame:
    """Daily `Close` (price index) or `Adj Close` (dividend-adjusted) for tickers, one column each."""
    def fetch():
        import yfinance as yf
        d = yf.download(sorted(tickers), start=start, auto_adjust=False, progress=False)
        out = d[field]
        if isinstance(out, pd.Series):
            out = out.to_frame(tickers[0])
        missing = [t for t in tickers if t not in out or out[t].dropna().empty]
        if missing:
            raise RuntimeError(f"Yahoo returned no data for {missing}")
        return out
    # drop today's row: it may be a partial, intraday print
    key = f"yahoo_{field.replace(' ', '')}_{start}_{'_'.join(sorted(tickers))}"
    df = cached(key, fetch, refresh=refresh)[tickers]
    return df[df.index < pd.Timestamp.utcnow().tz_localize(None).normalize()]
