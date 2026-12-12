import numpy as np
import pandas as pd
from factory.data import cftc
from factory.stats import positioning as pos


def _rec(date, oi, am_l, am_s, lm_l, lm_s):
    r = {f: "0" for f in cftc.FIELDS}
    r.update({"report_date_as_yyyy_mm_dd": f"{date}T00:00:00.000", "market_and_exchange_names": "E-MINI S&P 500",
              "open_interest_all": str(oi), "asset_mgr_positions_long": str(am_l), "asset_mgr_positions_short": str(am_s),
              "lev_money_positions_long": str(lm_l), "lev_money_positions_short": str(lm_s)})
    return r


def test_cftc_parse_nets_and_release_date():
    df = cftc.parse([_rec("2026-12-08", 1000, 600, 100, 50, 250), _rec("2026-12-01", 800, 400, 100, 50, 50)])
    assert list(df.index) == [pd.Timestamp("2026-12-01"), pd.Timestamp("2026-12-08")]   # sorted
    last = df.iloc[-1]
    assert last.asset_mgr_net == 500 and abs(last.asset_mgr_net_oi - 0.5) < 1e-12
    assert abs(last.lev_money_net_oi + 0.2) < 1e-12
    assert last.released == pd.Timestamp("2026-12-11")                                  # Tuesday -> Friday


def test_snapshot_and_label():
    s = pd.Series(np.r_[np.zeros(200), [0.0, 1.0]], index=pd.date_range("2020-01-03", periods=202, freq="W-FRI"))
    s.iloc[:200] = np.random.default_rng(0).normal(0, 0.1, 200)
    snap = pos.snapshot(s, window=156)
    assert snap["pctile_all"] == 1.0 and snap["z"] > 3
    assert pos.label(snap["z"]) == "crowded long" and pos.label(-2) == "light" and pos.label(0.2) == "neutral"


def test_forward_test_finds_planted_contrarian_link():
    rng = np.random.default_rng(1)
    n = 900
    idx = pd.date_range("2008-01-04", periods=n, freq="W-FRI")
    z = pd.Series(np.convolve(rng.normal(size=n + 51), np.ones(52) / 52 ** 0.5, "valid")[:n], index=idx)
    # weekly return falls as z rises: forward 52-week return is negatively related to z
    r = 0.002 - 0.002 * z.values + rng.normal(0, 0.01, n)
    price = pd.Series(100 * np.exp(np.cumsum(r)), index=idx).shift(-1).dropna()
    out = pos.forward_test(z, price, horizon=52)
    assert out["slope"] < 0 and out["t"] < -2
    assert out["buckets"]["> 1.5"]["mean"] < out["buckets"]["< -1.5"]["mean"]
