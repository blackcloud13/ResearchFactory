import numpy as np
import pandas as pd
import pytest
from factory.backtest import engine


def _walk(n=500, seed=0, mu=0.0, sigma=0.02):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(mu, sigma, n))), idx, name="X")
    open_ = close.shift(1).fillna(100) * np.exp(rng.normal(0, sigma / 3, n))
    return close, open_


def test_buy_and_hold_matches_the_asset():
    close, open_ = _walk()
    r = engine.run(pd.Series(1.0, close.index, name="X"), close, open_, engine.Costs(trade_bps=0))
    # decided at the first close, bought at the second open, held to the end
    assert r.equity.iloc[-1] == pytest.approx(close.iloc[-1] / open_.iloc[1], rel=1e-9)


def test_close_only_buy_and_hold():
    close, _ = _walk()
    r = engine.run(pd.Series(1.0, close.index, name="X"), close, None, engine.Costs(trade_bps=0))
    assert r.equity.iloc[-1] == pytest.approx(close.iloc[-1] / close.iloc[1], rel=1e-9)


def test_short_stays_at_target_weight():
    close, open_ = _walk(mu=0.003)   # rising market, painful short
    r = engine.run(pd.Series(-1.0, close.index, name="X"), close, open_)
    assert r.weights.iloc[2:]["X"].eq(-1.0).all()


def test_ruin_stops_at_zero():
    idx = pd.date_range("2020-01-01", periods=5)
    close = pd.Series([100, 100, 300, 300, 300], idx, name="X", dtype=float)
    r = engine.run(pd.Series(-1.0, idx, name="X"), close, None)
    assert r.ruined and r.equity.iloc[-1] == 0 and (r.equity >= 0).all()


def test_no_lookahead():
    close, open_ = _walk(n=2000, seed=3)
    same_day_sign = np.sign(close.pct_change()).fillna(0)        # knows today's move at today's close
    r = engine.run(same_day_sign, close, open_, engine.Costs(trade_bps=0))
    assert abs(r.stats["sharpe"]) < 1.0                           # a leaky engine would show a huge Sharpe


def test_costs_reduce_returns():
    close, open_ = _walk()
    flip = pd.Series(np.where(np.arange(len(close)) % 2, 1.0, -1.0), close.index)
    free = engine.run(flip, close, open_, engine.Costs(trade_bps=0)).equity.iloc[-1]
    paid = engine.run(flip, close, open_, engine.Costs(trade_bps=10)).equity.iloc[-1]
    assert paid < free


def test_regime_target_mapping():
    reg = pd.Series(["Bull", None, "Bear", "Sideways"])
    t = engine.regime_target(reg, {"Bull": 1, "Sideways": 0, "Bear": -1})
    assert t.tolist() == [1.0, 0.0, -1.0, 0.0]
