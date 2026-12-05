"""Ported from HedgeOne tests/test_portfolio.py and tests/test_risk.py."""
import pandas as pd
import pytest
from factory.backtest.portfolio import ConstructionConfig, PortfolioConstructor, VolTargetSizer
from factory.backtest.risk import KillSwitchTriggered, RiskControls, cap_clusters


def _equal(universe):
    return pd.Series({s: 1 / len(universe) for s in universe})


def _ranked(universe):
    return pd.Series({s: float(i) for i, s in enumerate(universe)})


def test_sizer_scales_and_respects_caps(sample_prices, sample_universe):
    assert VolTargetSizer(0.10).scale(_equal(sample_universe), sample_prices).abs().sum() > 0
    capped = VolTargetSizer(10.0, max_gross=1.0).scale(_equal(sample_universe), sample_prices)
    assert capped.abs().sum() <= 1 + 1e-9


def test_sizer_risk_multiplier_and_zero_weights(sample_prices, sample_universe):
    s = VolTargetSizer(0.10)
    full = s.scale(_equal(sample_universe), sample_prices, 1.0)
    half = s.scale(_equal(sample_universe), sample_prices, 0.5)
    assert half.abs().sum() < full.abs().sum()
    assert (s.scale(pd.Series({"bitcoin": 0.0}), sample_prices) == 0).all()
    assert s.scale(pd.Series(dtype=float), sample_prices).empty


def test_crypto_ppy_lowers_leverage(sample_prices, sample_universe):
    w = _equal(sample_universe)
    assert VolTargetSizer(0.10, ppy=365).scale(w, sample_prices).abs().sum() < VolTargetSizer(0.10, ppy=252).scale(w, sample_prices).abs().sum()


def test_constructor_books(sample_prices, sample_universe):
    long_only = PortfolioConstructor(ConstructionConfig(short_quantile=0.0)).construct(_ranked(sample_universe), sample_prices)
    assert (long_only >= 0).all()
    ls = PortfolioConstructor().construct(_ranked(sample_universe), sample_prices)
    assert (ls > 0).any() and (ls < 0).any()
    assert PortfolioConstructor().construct(pd.Series(dtype=float), sample_prices).empty
    zero = PortfolioConstructor().construct(_ranked(sample_universe), sample_prices, risk_multiplier=0.0)
    assert zero.abs().sum() < 1e-9


def test_rebalance_threshold_keeps_current(sample_prices, sample_universe):
    cur = pd.Series({s: 0.1 for s in sample_universe})
    out = PortfolioConstructor(ConstructionConfig(rebalance_threshold=0.99, short_quantile=0.0)).construct(
        _ranked(sample_universe), sample_prices, current_weights=cur)
    pd.testing.assert_series_equal(out, cur)


def test_risk_caps():
    rc = RiskControls(max_single_name=0.15)
    assert rc.apply(pd.Series({"a": 0.3, "b": 0.05, "c": -0.2})).abs().max() <= 0.15 + 1e-9
    out = RiskControls(max_single_name=1.0, max_cluster=0.3).apply(pd.Series({"a": 0.2, "b": 0.2, "c": 0.1}), {"a": "L1", "b": "L1", "c": "x"})
    assert out[["a", "b"]].abs().sum() <= 0.3 + 1e-9
    assert cap_clusters(pd.Series({"a": 0.2, "b": 0.2}), {"a": "L1", "b": "L1"}, 0.3).abs().sum() == pytest.approx(0.3)


def test_net_zero_and_empty():
    assert abs(RiskControls(max_single_name=1.0, enforce_net_zero=True).apply(pd.Series({"a": 0.4, "b": 0.1, "c": -0.2})).sum()) < 1e-9
    assert RiskControls().apply(pd.Series(dtype=float)).empty


def test_kill_switch(tmp_path):
    ks = tmp_path / "KILL_SWITCH"
    rc = RiskControls(kill_switch_path=ks)
    assert not rc.is_kill_switch_active()
    ks.touch()
    with pytest.raises(KillSwitchTriggered):
        rc.apply(pd.Series({"a": 0.5}))
