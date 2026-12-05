"""Re-run triton2's latest H004-H007 runs through factory.backtest.engine and print a Markdown table.

Usage: python scripts/triton2_rerun.py /path/to/triton2

Reads only the equity_curve.csv files triton2 saved (they carry Open, Close and the Regime label, or the lead
and target closes for H007), so no data download is needed. Settings applied to every run:
- costs 5 bp one way (triton2 used 1 bp); short borrow 12% a year for crypto, 2% otherwise
- 365 periods a year for crypto, 252 otherwise
- H004/H005: Bull +100%, Sideways flat, Bear -100%, rebalanced daily, traded at the next open
- H006: buy and hold; H007: sign of the lead's daily change, traded at the target's next close
"""
from __future__ import annotations
import glob
import os
import sys
import numpy as np
import pandas as pd
import yaml
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from factory.backtest import engine
from factory.stats import performance as perf


def latest_runs(root: str) -> list[dict]:
    rows = []
    for f in glob.glob(f"{root}/journals/runs/H00[4-7]/*/run_summary.yaml"):
        d = yaml.safe_load(open(f))
        p = d.get("params", {})
        rows.append({"hyp": d["hypothesis_id"], "sym": (d.get("symbols") or ["?"])[0], "ts": d["timestamp_utc"],
                     "dir": os.path.dirname(f), "old": d["metrics"], "snap": str(d.get("dataset_snapshot")),
                     "bull": p.get("bull_weight")})
    df = pd.DataFrame(rows)
    df = df[(df["bull"].isna()) | (df["bull"] == 1.0)]                   # skip the 10% sizing trials
    df = df[~df["snap"].str.contains("2state")]                           # keep the 3-state runs triton2 promoted
    return df.sort_values("ts").groupby(["hyp", "sym"]).tail(1).to_dict("records")


def rerun(r: dict) -> dict:
    e = pd.read_csv(f"{r['dir']}/equity_curve.csv", parse_dates=["Date"]).set_index("Date")
    sym = r["sym"]
    if r["hyp"] == "H007":
        lead, tgt = sym.split("->")
        ppy = perf.periods_per_year(tgt)
        target = np.sign(e[lead].pct_change()).fillna(0)
        res = engine.run(target, e[tgt].rename(tgt), None, engine.Costs(5, 0.02), ppy)
    else:
        ppy = perf.periods_per_year(sym)
        borrow = 0.12 if ppy == 365 else 0.02
        target = pd.Series(1.0, e.index) if r["hyp"] == "H006" else engine.regime_target(
            e["Regime"], {"Bull": 1.0, "Sideways": 0.0, "Bear": -1.0})
        res = engine.run(target, e["Close"].rename(sym), e["Open"].rename(sym), engine.Costs(5, borrow), ppy)
    return {"hyp": r["hyp"], "sym": sym, "old_sharpe": r["old"].get("sharpe"), "old_return": r["old"].get("total_return"),
            "sharpe": res.stats["sharpe"], "total_return": res.stats["total_return"],
            "max_dd": res.stats["max_drawdown"], "ruined": res.ruined, "_returns": res.returns.iloc[1:]}


def main(root: str) -> None:
    out = [rerun(r) for r in latest_runs(root)]
    df = pd.DataFrame(out).sort_values(["sym", "hyp"])
    print("| Asset | Hypothesis | Sharpe (triton2) | Sharpe (fixed) | Total return (triton2) | Total return (fixed) | Max drawdown | Ruined |")
    print("|---|---|---:|---:|---:|---:|---:|---|")
    for _, x in df.iterrows():
        print(f"| {x.sym} | {x.hyp} | {x.old_sharpe:.2f} | {x.sharpe:.2f} | {x.old_return:+.0%} | {x.total_return:+.0%} | {x.max_dd:.0%} | {'yes' if x.ruined else ''} |")
    timing = df[df.hyp != "H006"]
    best = timing.loc[timing.sharpe.idxmax()]
    d = perf.deflated_sharpe(best["_returns"], n_trials=21, trial_sharpes_std=float(timing.sharpe.std()),
                             ppy=perf.periods_per_year(best.sym.split("->")[-1]))
    print(f"\nBest timing strategy: {best.hyp} {best.sym}, Sharpe {d['sharpe']:.2f}; luck benchmark for 21 trials "
          f"{d['luck_benchmark']:.2f}; probability it beats luck {d['probability']:.0%}")
    bh = df[df.hyp == "H006"].set_index("sym")
    beats = sum(1 for _, x in timing.iterrows() if x.sym in bh.index and x.sharpe > bh.loc[x.sym, "sharpe"])
    print(f"Timing runs with a buy-and-hold comparison that beat it on Sharpe: {beats} of {timing.sym.isin(bh.index).sum()}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../triton2")
