"""Consensus earnings estimates, kept by hand in data/estimates/consensus.csv (no network).

There is no free API for index-level consensus EPS, so each row is one figure copied from a published
source (FactSet Earnings Insight is free weekly) with its date and URL. Long format:
    as_of, index, metric, value, source, note
Add new rows rather than editing old ones, so the file keeps a history of how estimates moved.
Rows whose source is `assumption` are guesses and are flagged as such in study output."""
from __future__ import annotations
import os
from pathlib import Path
import pandas as pd

PATH = Path(os.environ.get("FACTORY_ESTIMATES", Path(__file__).resolve().parents[2] / "data" / "estimates" / "consensus.csv"))


def load(path: str | Path | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or PATH, parse_dates=["as_of"], dtype={"index": str, "metric": str, "source": str, "note": str})
    need = {"as_of", "index", "metric", "value", "source"}
    if not need <= set(df.columns):
        raise ValueError(f"estimates file needs columns {sorted(need)}")
    df["note"] = df.get("note", "").fillna("")
    return df.sort_values("as_of")


def snapshot(df: pd.DataFrame, index: str, as_of: str | None = None) -> dict:
    """Latest row per metric for one index, on or before `as_of`:
    {metric: {"value", "as_of", "source", "note", "guess"}}."""
    d = df[df["index"] == index]
    if as_of is not None:
        d = d[d.as_of <= pd.Timestamp(as_of)]
    out = {}
    for _, r in d.groupby("metric").tail(1).iterrows():
        out[r.metric] = {"value": float(r.value), "as_of": str(r.as_of.date()), "source": r.source, "note": r.note,
                         "guess": r.source.strip().lower() == "assumption"}
    return out


def price_on(df: pd.DataFrame, index: str, date: str) -> float | None:
    """Price recorded in the estimates file for `index` on exactly `date`, if any."""
    d = df[(df["index"] == index) & (df.metric == "price") & (df.as_of == pd.Timestamp(date))]
    return float(d.value.iloc[-1]) if len(d) else None
