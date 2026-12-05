"""Risk controls, ported from HedgeOne (risk/controls.py): kill switch, single-name cap, cluster cap, net-zero."""
from __future__ import annotations
from pathlib import Path
import pandas as pd


class KillSwitchTriggered(RuntimeError):
    """Raised when the KILL_SWITCH sentinel file exists."""


def cap_clusters(weights: pd.Series, cluster_map: dict[str, str], cap: float) -> pd.Series:
    """Scale down any cluster (chain, sector, asset class) whose gross exposure exceeds `cap`."""
    out = weights.copy()
    groups: dict[str, list[str]] = {}
    for sym, c in (cluster_map or {}).items():
        if sym in out.index:
            groups.setdefault(c, []).append(sym)
    for syms in groups.values():
        gross = out[syms].abs().sum()
        if gross > cap:
            out[syms] *= cap / gross
    return out


class RiskControls:
    """Apply, in order: kill switch, single-name cap, cluster cap, optional net-zero."""

    def __init__(self, max_single_name: float = 0.15, max_cluster: float = 0.30, enforce_net_zero: bool = False,
                 kill_switch_path: Path | str = "KILL_SWITCH") -> None:
        self.max_single_name, self.max_cluster = max_single_name, max_cluster
        self.enforce_net_zero = enforce_net_zero
        self.kill_switch_path = Path(kill_switch_path)

    def is_kill_switch_active(self) -> bool:
        return self.kill_switch_path.exists()

    def apply(self, weights: pd.Series, cluster_map: dict[str, str] | None = None) -> pd.Series:
        if self.is_kill_switch_active():
            raise KillSwitchTriggered(f"kill switch file present: {self.kill_switch_path}")
        out = weights.clip(-self.max_single_name, self.max_single_name)
        if cluster_map:
            out = cap_clusters(out, cluster_map, self.max_cluster)
        if self.enforce_net_zero:
            out = net_zero(out)
        return out


def net_zero(weights: pd.Series) -> pd.Series:
    """Rescale the long and short books to the same gross so net exposure is zero."""
    longs, shorts = weights[weights > 0], weights[weights < 0]
    if longs.empty or shorts.empty:
        return weights
    avg = (longs.sum() + shorts.abs().sum()) / 2
    out = weights.copy()
    out[longs.index] *= avg / longs.sum()
    out[shorts.index] *= avg / shorts.abs().sum()
    return out
