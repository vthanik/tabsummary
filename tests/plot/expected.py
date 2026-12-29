"""The public data of the figures, and the numbers that R gave for them."""

from functools import cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]


@cache
def _read(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


def data(name):
    """A new copy each time, so that a test can change it."""
    return _read(name).copy()


@cache
def _numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    table["value"] = pd.to_numeric(table["value"])
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, table["value"], strict=True))


def from_r(figure, group, at, stat):
    return _numbers()[figure, group, str(at), stat]


def has_r(figure, group, at, stat):
    return (figure, group, str(at), stat) in _numbers()


def alt():
    labs = data("labs")
    return labs[labs["test"].str.startswith("Alanine")]
