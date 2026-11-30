"""File cache for downloaded series. Each dataset is one CSV under CACHE_DIR with a sidecar
.meta.json holding the fetch time. Loaders call `cached(key, fetch_fn, max_age_hours)`."""
from __future__ import annotations
import json, os, time
from pathlib import Path
from typing import Callable
import pandas as pd

CACHE_DIR = Path(os.environ.get("FACTORY_CACHE", Path(__file__).resolve().parents[2] / ".cache"))


def _paths(key: str) -> tuple[Path, Path]:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in key)
    return CACHE_DIR / f"{safe}.csv", CACHE_DIR / f"{safe}.meta.json"


def cached(key: str, fetch: Callable[[], pd.DataFrame], max_age_hours: float = 24, refresh: bool = False) -> pd.DataFrame:
    csv, meta = _paths(key)
    if not refresh and csv.exists() and meta.exists():
        age_h = (time.time() - json.loads(meta.read_text())["fetched"]) / 3600
        if age_h < max_age_hours:
            return pd.read_csv(csv, index_col=0, parse_dates=True)
    try:
        df = fetch()
    except Exception:
        if csv.exists():  # network failed: fall back to stale cache rather than crash
            return pd.read_csv(csv, index_col=0, parse_dates=True)
        raise
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv)
    meta.write_text(json.dumps({"fetched": time.time(), "rows": len(df), "cols": list(map(str, df.columns))}))
    return df
