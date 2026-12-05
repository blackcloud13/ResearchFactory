import warnings
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("hmmlearn")
from factory.stats import regimes

warnings.filterwarnings("ignore", category=DeprecationWarning)


def _two_regimes(n=1000, block=100, seed=0):
    """Alternating 100-day blocks: calm and rising, then volatile and falling. Returns (close, truth)."""
    rng = np.random.default_rng(seed)
    wild = (np.arange(n) // block) % 2 == 1
    r = np.where(wild, rng.normal(-0.004, 0.03, n), rng.normal(0.003, 0.005, n))
    idx = pd.date_range("2020-01-01", periods=n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=idx), pd.Series(np.where(wild, "Bear", "Bull"), idx)


def test_labels_do_not_change_when_future_data_is_added():
    close, _ = _two_regimes()
    short = regimes.causal_regimes(close.iloc[:600], n_states=2, refit_every=50)
    full = regimes.causal_regimes(close, n_states=2, refit_every=50)
    pd.testing.assert_series_equal(short["rank"], full["rank"].iloc[:600])


def test_finds_the_planted_regimes():
    close, truth = _two_regimes()
    reg = regimes.causal_regimes(close, n_states=2, refit_every=50)["regime"]
    labelled = reg.notna()
    assert (reg[labelled] == truth[labelled]).mean() > 0.8


def test_no_labels_during_warm_up():
    close, _ = _two_regimes()
    reg = regimes.causal_regimes(close, n_states=2, min_train=252, refit_every=50)
    assert reg["regime"].iloc[:252].isna().all()
