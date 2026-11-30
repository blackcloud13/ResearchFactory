"""Command line: python -m factory run <config.yaml> [--refresh] [--out DIR]
                 python -m factory list"""
from __future__ import annotations
import argparse, datetime as dt, json, shutil
from pathlib import Path
import numpy as np
from . import config, studies

ROOT = Path(__file__).resolve().parents[1]


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    return o


def run(cfg_path: str, refresh: bool, out: str | None) -> Path:
    cfg = config.load(cfg_path)
    mod = studies.get(cfg["study"])
    results, charts = mod.run(cfg, refresh=refresh)
    results["_meta"] = {"study": cfg["study"], "config": cfg_path, "run_at": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"}
    results["meta"] = results.pop("_meta")
    dest = Path(out) if out else ROOT / "outputs" / cfg["study"] / dt.date.today().isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "results.json").write_text(json.dumps(_clean(results), indent=1))
    (dest / "chart.json").write_text(json.dumps(_clean(charts)))
    tpl = Path(mod.__file__).parent / "report.html"
    if tpl.exists():
        shutil.copy(tpl, dest / "index.html")
    return dest


def main(argv=None):
    p = argparse.ArgumentParser(prog="factory")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a study from a config file")
    r.add_argument("config")
    r.add_argument("--refresh", action="store_true", help="ignore the data cache and re-download")
    r.add_argument("--out", help="output directory (default outputs/<study>/<date>)")
    sub.add_parser("list", help="list configs")
    a = p.parse_args(argv)
    if a.cmd == "list":
        for c in sorted((ROOT / "configs").glob("*.yaml")):
            print(c.relative_to(ROOT))
    else:
        print(run(a.config, a.refresh, a.out))


if __name__ == "__main__":
    main()
