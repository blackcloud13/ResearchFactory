"""CFTC Commitments of Traders (COT), Traders in Financial Futures (TFF) report, via the CFTC's free
Socrata API (no key). Hosts needed: publicreporting.cftc.gov.

Weekly positions as of Tuesday's close, published the following Friday afternoon (US Eastern). Use
`released` (report date + 3 days) when lining positions up with prices, or the study looks ahead.

TFF splits reportable traders into dealers (sell-side), asset managers (pension funds, mutual funds,
insurers: slow, real-money), leveraged funds (hedge funds, CTAs: fast money) and other reportables;
small traders are non-reportable. History starts June 2006.

Contract codes for US equity index futures (cftc_contract_market_code), kept continuous across renames:
    13874A  E-mini S&P 500            ($50 x index)
    209742  E-mini Nasdaq-100         ($20 x index)
    124603  E-mini Dow ($5)           ($5 x index)
    13874U  Micro E-mini S&P 500, 209747 Micro Nasdaq-100, 124608 Micro Dow (since 2020/2022)
"""
from __future__ import annotations
import pandas as pd
import requests
from .cache import cached

DATASETS = {"futures_only": "gpe5-46if", "combined": "yw9f-hn96"}   # TFF futures-only / futures+options
URL = "https://publicreporting.cftc.gov/resource/{}.json"
RELEASE_LAG_DAYS = 3   # Tuesday positions, Friday release

# API field -> our column. Long and short are contracts; spread positions (offsetting long and short
# in the same group) are left out of net positioning.
FIELDS = {
    "report_date_as_yyyy_mm_dd": "date",
    "market_and_exchange_names": "market",
    "open_interest_all": "open_interest",
    "dealer_positions_long_all": "dealer_long", "dealer_positions_short_all": "dealer_short",
    "asset_mgr_positions_long": "asset_mgr_long", "asset_mgr_positions_short": "asset_mgr_short",
    "lev_money_positions_long": "lev_money_long", "lev_money_positions_short": "lev_money_short",
    "other_rept_positions_long": "other_rept_long", "other_rept_positions_short": "other_rept_short",
    "nonrept_positions_long_all": "nonrept_long", "nonrept_positions_short_all": "nonrept_short",
}
GROUPS = ("dealer", "asset_mgr", "lev_money", "other_rept", "nonrept")


def parse(records: list[dict]) -> pd.DataFrame:
    """API records -> one row per report date, numeric contract counts plus for each trader group
    `<g>_net` (long - short, contracts) and `<g>_net_oi` (net as a share of open interest), and
    `released`, the date the figures became public."""
    if not records:
        raise ValueError("CFTC returned no rows")
    df = pd.DataFrame(records)
    missing = [f for f in FIELDS if f not in df]
    if missing:
        raise ValueError(f"CFTC records lack fields {missing}")
    df = df[list(FIELDS)].rename(columns=FIELDS)
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    num = [c for c in df if c not in ("date", "market")]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    df = df.drop_duplicates("date", keep="last").set_index("date").sort_index()
    for g in GROUPS:
        df[f"{g}_net"] = df[f"{g}_long"] - df[f"{g}_short"]
        df[f"{g}_net_oi"] = df[f"{g}_net"] / df["open_interest"]
    df["released"] = df.index + pd.Timedelta(days=RELEASE_LAG_DAYS)
    df.index.name = "date"
    return df


def tff(code: str, report: str = "futures_only", start: str = "2006-01-01", refresh: bool = False) -> pd.DataFrame:
    """Weekly TFF positions for one contract market code, indexed by report (Tuesday) date."""
    ds = DATASETS[report]

    def fetch():
        params = {"$select": ",".join(FIELDS), "$where": f"cftc_contract_market_code='{code}' AND report_date_as_yyyy_mm_dd >= '{start}'",
                  "$order": "report_date_as_yyyy_mm_dd", "$limit": 50000}
        r = requests.get(URL.format(ds), params=params, timeout=120)
        r.raise_for_status()
        return parse(r.json())

    # weekly data: a 24h cache is fresh enough and avoids hammering the API
    df = cached(f"cftc_tff_{report}_{code}_{start}", fetch, refresh=refresh)
    df["released"] = pd.to_datetime(df["released"])
    return df


def many(codes: dict[str, str], report: str = "futures_only", start: str = "2006-01-01", refresh: bool = False) -> dict[str, pd.DataFrame]:
    """{label: code} -> {label: tff frame}."""
    return {k: tff(c, report, start, refresh) for k, c in codes.items()}
