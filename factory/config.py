from __future__ import annotations
from pathlib import Path
import yaml


def load(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text())
    if "study" not in cfg:
        raise ValueError(f"{path}: config needs a 'study' key naming a module under factory/studies/")
    cfg["_path"] = str(path)
    return cfg
