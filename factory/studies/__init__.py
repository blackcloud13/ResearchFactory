"""Each study is a package factory/studies/<name>/ exposing run(cfg, refresh) -> (results, charts)."""
import importlib


def get(name: str):
    return importlib.import_module(f"factory.studies.{name}")
