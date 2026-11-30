"""FRED series via the public fredgraph CSV endpoint (no API key). Host needed: fred.stlouisfed.org.
Note: ICE BofA credit spread series on FRED only carry about 3 years of history."""
from __future__ import annotations
import io
import pandas as pd
import requests
from .cache import cached

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def series(ids: list[str], refresh: bool = False) -> pd.DataFrame:
    """Columns are FRED ids; index is the observation date (frequency as published)."""
    frames = []
    for sid in ids:
        def fetch(sid=sid):
            r = requests.get(URL.format(sid), timeout=60)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True, na_values=["."])
            df.columns = [sid]
            return df
        frames.append(cached(f"fred_{sid}", fetch, refresh=refresh))
    return pd.concat(frames, axis=1)
