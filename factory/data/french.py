"""Ken French data library (Fama-French factors). Host needed: mba.tuck.dartmouth.edu.
Files are updated monthly with a lag of 1-2 months. Returns are converted from percent to decimals."""
from __future__ import annotations
import io, zipfile
import pandas as pd
import requests
from .cache import cached

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{}_CSV.zip"
DATASETS = {
    "ff5_daily": "F-F_Research_Data_5_Factors_2x3_daily",
    "mom_daily": "F-F_Momentum_Factor_daily",
}


def _parse(text: str) -> pd.DataFrame:
    """Read the first table in a French CSV: header row starts with ',', rows start with yyyymmdd."""
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith(","))
    rows = []
    for l in lines[start + 1:]:
        head = l.split(",")[0].strip()
        if not head.isdigit():
            break
        rows.append(l)
    df = pd.read_csv(io.StringIO("\n".join([lines[start]] + rows)), index_col=0)
    df.index = pd.to_datetime(df.index.astype(str), format="%Y%m%d")
    df.columns = [c.strip() for c in df.columns]
    return df.replace([-99.99, -999], pd.NA).astype(float) / 100.0


def dataset(name: str, refresh: bool = False) -> pd.DataFrame:
    def fetch():
        r = requests.get(BASE.format(DATASETS[name]), timeout=120)
        r.raise_for_status()
        z = zipfile.ZipFile(io.BytesIO(r.content))
        return _parse(z.read(z.namelist()[0]).decode("latin-1"))
    return cached(f"french_{name}", fetch, max_age_hours=24 * 7, refresh=refresh)


def factors_daily(refresh: bool = False) -> pd.DataFrame:
    """Mkt-RF, SMB, HML, RMW, CMA, Mom and RF, daily, as decimals."""
    ff = dataset("ff5_daily", refresh)
    mom = dataset("mom_daily", refresh)
    mom.columns = ["Mom"]
    return ff.join(mom, how="inner")
