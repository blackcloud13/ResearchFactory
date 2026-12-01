import io
import pandas as pd
import pytest
from factory.stats import valuation as v
from factory.data import estimates
from factory.studies.fair_value import valuation as fv, aggressive


def test_fair_pe_and_implied_erp_round_trip():
    pe = v.fair_pe(2.5, 3.5)
    assert pe == pytest.approx(100 / 6)
    assert v.implied_erp(pe, 2.5) == pytest.approx(3.5)
    with pytest.raises(ValueError):
        v.fair_pe(-2, 1)


def test_gordon_round_trip():
    pe = v.gordon_pe(0.75, 8.5, 0.04)
    assert v.gordon_implied_growth(pe, 0.75, 8.5) == pytest.approx(0.04)


def test_compound_percentile_rag():
    assert v.compound([0.1, 0.1]) == pytest.approx(0.21)
    assert v.percentile(3, pd.Series([1, 2, 3, 4])) == 0.75
    assert v.rag(0.95, 0.75, 0.9) == "red" and v.rag(0.8, 0.75, 0.9) == "amber" and v.rag(0.1, 0.75, 0.9) == "green"
    assert v.rag(0.1, 0.5, 0.2, higher_is_worse=False) == "red"


CSV = """as_of,index,metric,value,source,note
2026-01-02,SPX,fwd_pe,20,http://a,
2026-02-02,SPX,fwd_pe,18,http://b,
2026-02-02,SPX,price,5000,http://b,
2026-02-02,DJI,fwd_pe,16,assumption,guess
"""


def test_estimates_snapshot_takes_latest_and_flags_guesses():
    df = estimates.load(io.StringIO(CSV))
    s = estimates.snapshot(df, "SPX")
    assert s["fwd_pe"]["value"] == 18 and s["fwd_pe"]["as_of"] == "2026-02-02" and not s["fwd_pe"]["guess"]
    assert estimates.snapshot(df, "SPX", as_of="2026-01-15")["fwd_pe"]["value"] == 20
    assert estimates.snapshot(df, "DJI")["fwd_pe"]["guess"]
    assert estimates.price_on(df, "SPX", "2026-02-02") == 5000 and estimates.price_on(df, "SPX", "2026-01-02") is None


def test_scenarios_consistent_with_multiples():
    sc = {"erp": {"bear": 4.0, "base": 3.0, "bull": 2.0}, "weights": {"bear": 0.25, "base": 0.5, "bull": 0.25},
          "eps_adj": {"X": {"bear": -0.1, "base": 0.0, "bull": 0.0}}, "pe_rel": {"X": {"bear": 1, "base": 1, "bull": 1}}}
    out = fv.scenarios("X", pe_now=20.0, price=1000.0, real_yield=2.0, sc=sc)
    assert out["base"]["fair_pe"] == pytest.approx(20) and out["base"]["value"] == pytest.approx(1000)
    assert out["bear"]["value"] == pytest.approx(1000 * (100 / 6) * 0.9 / 20)
    assert out["consensus_as_given"]["gap"] == pytest.approx(0)
    est = {"fwd_pe": {"value": 20.0}}
    assert fv.current_pe(est, 110, 100) == pytest.approx(22)


def test_aggressive_flags_record_growth():
    idx = pd.date_range("1950-01-01", periods=200, freq="QS")
    cp = pd.Series([1.015 ** i for i in range(200)], index=idx)         # steady ~6%/yr
    gdp = cp * 10
    hist = aggressive.profit_history(cp, gdp)
    th = {"one_year_growth_pctile": [0.75, 0.9], "two_year_growth_pctile": [0.75, 0.9], "margin_vs_5y": [0.1, 0.2],
          "revenue_vs_10y": [1.25, 1.6], "it_margin_vs_5y": [0.1, 0.2], "profit_share_pctile": [0.8, 0.95]}
    est = {"eps_growth_cy1": {"value": 0.30}, "eps_growth_cy2": {"value": 0.15}}
    ts = {t["test"]: t["status"] for t in aggressive.tests(est, hist, th)}
    assert ts["Next-year EPS growth"] == "red" and ts["Two-year EPS growth"] == "red"
