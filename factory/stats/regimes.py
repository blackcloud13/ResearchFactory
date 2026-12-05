"""Causal (no look-ahead) Gaussian HMM regimes, ported from triton2 (dataloader/hmm_regime_detector.py).

The label on day t uses only data up to and including day t: the model is refitted every `refit_every`
rows on data before t, and the state is the forward-filtered posterior P(S_t | X_1..X_t), never the
smoothed (Viterbi) path. Trade on the label at the next open, never the same close.

States are ranked by the mean of the first feature (the 1-day log return), so with 3 states the labels
are Bear / Sideways / Bull. Needs `hmmlearn`.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

FEATURE_SETS = ("legacy", "h005")


def features(close: pd.Series, feature_set: str = "legacy") -> pd.DataFrame:
    """Causal features from closes. 'legacy' = 1-day return + 20-day vol (triton2 H004);
    'h005' adds 5/20-day returns, 10-day vol, 20-day drawdown and distance from the 50-day mean."""
    c = close.astype(float)
    r1 = np.log(c).diff()
    if feature_set == "legacy":
        return pd.DataFrame({"ret1": r1, "vol20": r1.rolling(20).std()})
    if feature_set == "h005":
        ma50, sd50 = c.rolling(50).mean(), c.rolling(50).std()
        return pd.DataFrame({
            "ret1": r1, "ret5": np.log(c).diff(5), "ret20": np.log(c).diff(20),
            "vol10": r1.rolling(10).std(), "vol20": r1.rolling(20).std(),
            "drawdown20": c / c.rolling(20).max() - 1, "ma50_dist_z": (c - ma50) / sd50.replace(0, np.nan)})
    raise ValueError(f"feature_set must be one of {FEATURE_SETS}")


def _fit(x: np.ndarray, k: int, seed: int, n_iter: int):
    from hmmlearn.hmm import GaussianHMM
    err = None
    for cov in ("full", "diag"):
        for min_covar in (1e-6, 1e-4, 1e-3):
            try:
                m = GaussianHMM(n_components=k, covariance_type=cov, n_iter=n_iter, random_state=seed, min_covar=min_covar)
                m.fit(x)
                return m
            except ValueError as e:
                err = e
    raise ValueError(f"HMM fit failed: {err}")


def _filter(m, x: np.ndarray) -> np.ndarray:
    """Forward-filtered posteriors P(S_t | X_1..X_t); uses nothing after t."""
    b = np.exp(m._compute_log_likelihood(x))
    a = np.zeros_like(b)
    prev = m.startprob_
    for t in range(len(x)):
        at = b[t] * (prev if t == 0 else a[t - 1] @ m.transmat_)
        a[t] = at / max(at.sum(), 1e-12)
    return a


def label(rank: int, k: int) -> str:
    if rank == 0:
        return "Bear"
    if rank == k - 1:
        return "Bull"
    return "Sideways" if k == 3 else f"Regime_{rank}"


def causal_regimes(close: pd.Series, n_states: int = 3, feature_set: str = "legacy", min_train: int = 252,
                   refit_every: int = 20, seed: int = 7, n_iter: int = 200) -> pd.DataFrame:
    """Walk-forward regimes. Returns a frame on close's index with columns `rank` (0 = most bearish, -1 = no label
    yet) and `regime` (Bear/Sideways/Bull, None before the first label)."""
    f = features(close, feature_set)
    ok = f.notna().all(axis=1).to_numpy()
    x = f.loc[ok].to_numpy()
    if len(x) <= max(min_train, n_states * 10):
        raise ValueError("not enough rows to fit the HMM")
    ranks = np.full(len(x), -1)
    m = alpha = rank_of = None
    for j in range(min_train, len(x)):
        if m is None or (j - min_train) % refit_every == 0:
            m = _fit(x[:j], n_states, seed, n_iter)            # fitted on rows before j only
            rank_of = {s: r for r, s in enumerate(np.argsort(m.means_[:, 0]))}
            alpha = _filter(m, x[:j])[-1]
        e = np.exp(m._compute_log_likelihood(x[j:j + 1])[0])
        alpha = e * (alpha @ m.transmat_)
        alpha = alpha / max(alpha.sum(), 1e-12)
        ranks[j] = rank_of[int(np.argmax(alpha))]
    out = pd.DataFrame({"rank": -1}, index=close.index)
    out.loc[ok, "rank"] = ranks
    out["regime"] = [label(int(r), n_states) if r >= 0 else None for r in out["rank"]]
    return out
