"""Data loaders. Each source module exposes plain functions returning DataFrames indexed by date,
cached on disk under .cache/ (override with FACTORY_CACHE). Add a new source as its own module."""
from . import yahoo, fred, french, estimates, cftc  # noqa: F401
