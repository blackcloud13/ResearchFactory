import math
import numpy as np
import pandas as pd
import pytest
from factory.stats import performance as perf


def _rets(n=252, mu=0.001, sigma=0.02, seed=1234):
    return pd.Series(np.random.default_rng(seed).normal(mu, sigma, n), index=pd.date_range("2022-01-01", periods=n))


def test_periods_per_year():
    assert perf.periods_per_year("BTC-USD") == 365
    assert perf.periods_per_year("^DJI") == 252 and perf.periods_per_year("EURUSD=X") == 252


def test_sharpe_scales_with_periods_per_year():
    r = _rets()
    assert perf.sharpe(r, 365) / perf.sharpe(r, 252) == pytest.approx(math.sqrt(365 / 252))


def test_summary_cumulative_and_drawdown():
    s = perf.summary(pd.Series([0.01] * 10, index=pd.date_range("2022-01-01", periods=10)))
    assert s["total_return"] == pytest.approx(1.01 ** 10 - 1)
    assert s["max_drawdown"] == 0.0
    s = perf.summary(_rets())
    assert s["max_drawdown"] <= 0 and 0 <= s["hit_rate"] <= 1


def test_summary_worst_days_sorted_and_exposure():
    r = _rets(n=50)
    s = perf.summary(r, weights=pd.DataFrame({"a": [0.3] * 50, "b": [-0.2] * 50}, index=r.index))
    vals = [v for _, v in s["worst_10_days"]]
    assert len(vals) == 10 and vals == sorted(vals)
    assert s["avg_gross_exposure"] == pytest.approx(0.5)


def test_summary_empty_raises():
    with pytest.raises(ValueError, match="empty"):
        perf.summary(pd.Series([np.nan] * 5))


def test_expected_max_sharpe_grows_with_trials():
    assert perf.expected_max_sharpe(1, 0.4) == 0
    assert 0 < perf.expected_max_sharpe(10, 0.4) < perf.expected_max_sharpe(100, 0.4)


def test_deflated_sharpe_rejects_best_of_many_noise():
    # 50 zero-edge strategies over 6 years: the best looks good on its own but should not survive deflation
    trials = [_rets(n=1500, mu=0.0, sigma=0.01, seed=s) for s in range(50)]
    sharpes = [perf.sharpe(t) for t in trials]
    best = trials[int(np.argmax(sharpes))]
    d = perf.deflated_sharpe(best, n_trials=50, trial_sharpes_std=float(np.std(sharpes)))
    assert d["sharpe"] > 0.3 and d["probability"] < 0.95


def test_deflated_sharpe_keeps_a_real_edge():
    r = _rets(n=1500, mu=0.002, sigma=0.01, seed=7)   # Sharpe about 3
    assert perf.deflated_sharpe(r, n_trials=50, trial_sharpes_std=0.4)["probability"] > 0.99
