"""The same data give the same table, whatever the order of their rows and columns."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

import tabsummary as ts

DATA = Path(__file__).resolve().parents[2] / "docs/examples/data"
ARMS = {"TRT01A": ["Placebo", "Low Dose", "High Dose"]}
VISITS = {"AVISIT": ["Week 8", "Week 16", "Week 24"]}
Mix = Callable[[pd.DataFrame], Any]


def rows(seed: int) -> Mix:
    return lambda data: data.sample(frac=1, random_state=seed)


def columns(data: pd.DataFrame) -> Any:
    order = np.random.default_rng(3).permutation(data.shape[1])
    return data.iloc[:, order]


def in_polars(data: pd.DataFrame) -> Any:
    return pl.from_pandas(rows(4)(data), include_index=False)


def read(name: str, mix: Mix) -> Any:
    return mix(pd.read_csv(DATA / f"{name}.csv"))


def safety(mix: Mix, name: str | None = None, **words: Any) -> Any:
    study = ts.subject_data(
        read("adsl", mix), id="USUBJID", by="TRT01A", levels=ARMS, where={"SAFFL": "Y"}
    )
    return study.table(*[read(name, mix)] if name else [], **words)


def baseline(mix: Mix) -> Any:
    table = safety(mix, total=True).add_summary("AGE").add_count(["SEX", "RACE"])
    return table.add_comparison("p-value")


def adverse_events(mix: Mix) -> Any:
    table = safety(mix, "adae").add_count(rows="Any event")
    table = table.add_count("AEDECOD", inside="AEBODSYS", sort="frequency")
    return table.add_comparison("p-value", reference="Placebo", p_adjust="holm")


def worst_severity(mix: Mix) -> Any:
    severity = {"AESEV": ["MILD", "MODERATE", "SEVERE"]}
    return safety(mix, "adae", per_subject=severity).add_count("AESEV")


def repeated_measures(mix: Mix) -> Any:
    table = safety(mix, "adeg", where={"AVISITN": ">1"}, levels=VISITS)
    return table.add_model(
        "mmrm",
        value="CHG",
        time="AVISIT",
        predictors=["TRT01A*AVISIT", "BASE*AVISIT"],
        reference={"TRT01A": "Placebo"},
        stats=["n", "estimate (90% ci)", "p-value"],
    )


TABLES = [baseline, adverse_events, worst_severity, repeated_measures]


@pytest.mark.parametrize("mix", [rows(1), rows(2), columns, in_polars])
@pytest.mark.parametrize("table", TABLES, ids=lambda f: f.__name__)
def test_the_order_of_the_data_changes_nothing(table: Any, mix: Mix) -> None:
    first, again = table(lambda data: data), table(mix)
    assert str(again) == str(first)
    assert any(c.isdigit() for c in str(first))
