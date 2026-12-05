import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_prices() -> pd.DataFrame:
    """300 days of synthetic closes for five assets (from HedgeOne's fixtures)."""
    rng = np.random.default_rng(42)
    syms = ["bitcoin", "ethereum", "solana", "cardano", "chainlink"]
    idx = pd.date_range("2022-01-01", periods=300, freq="D")
    return pd.DataFrame({s: rng.uniform(100, 50_000) * np.exp(np.cumsum(rng.normal(0.001, 0.03, 300))) for s in syms}, index=idx)


@pytest.fixture
def sample_universe(sample_prices) -> list[str]:
    return list(sample_prices.columns)
