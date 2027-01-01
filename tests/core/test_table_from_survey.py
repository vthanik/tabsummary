"""Survey weights. The new tables have none, so the values of the old tables of surveys
are reached with ``ts.stat.survey_mean`` and its neighbours.

The values are those of the R package survey, in ``validation/expected/survey.csv``. The
other values of that file are checked in ``tests/stat/test_survey.py``.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

HOME = Path(__file__).parents[2] / "validation"
near = partial(pytest.approx, rel=1e-7)


def _expected() -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = defaultdict(dict)
    with (HOME / "expected/survey.csv").open() as file:
        for line in csv.DictReader(file):
            out[line["test"]][line["element"]] = float(line["value"])
    return out


R = _expected()


def schools() -> tuple[pd.DataFrame, Any]:
    data = pd.read_csv(HOME / "data/survey_apistrat.csv")
    return data, ts.stat.survey_design(data["pw"], strata=data["stype"])


def check(found: Any, want: dict[str, float]) -> None:
    assert 100 * found.estimate == near(want["percent"])
    assert 100 * found.conf_low == near(want["low"])
    assert 100 * found.conf_high == near(want["high"])


@pytest.mark.parametrize("awards", ["No", "Yes"])
def test_a_share_in_a_part_of_the_schools(awards: str) -> None:
    """The weights add up to the schools of the whole state."""
    data, design = schools()
    inside, wide = data["awards"] == awards, data["sch_wide"] == "Yes"
    want = R[f"table awards {awards}"]
    one = pd.Series(1, index=data.index)
    size = ts.stat.survey_total(one, design, where=inside)
    assert size.estimate == near(want["N"])
    count = ts.stat.survey_total(wide.astype(int), design, where=inside)
    assert count.estimate == near(want["n wide"])
    check(ts.stat.survey_proportion(wide, design, where=inside), want)


@pytest.mark.parametrize("base", ["known", "group"])
def test_schools_without_an_answer(base: str) -> None:
    """Left out, or a part of the 100 %: both have their own standard error."""
    data, _ = schools()
    answer = data["sch_wide"].where(data["api00"] <= 700)
    if base == "known":
        keep = answer.notna()
        data, answer = data[keep], answer[keep]
    design = ts.stat.survey_design(data["pw"], strata=data["stype"])
    found = ts.stat.survey_proportion(
        answer == "Yes", design, where=data["awards"] == "No"
    )
    check(found, R[f"table missing {base}"])


def test_a_health_survey_with_clusters() -> None:
    """High cholesterol by race, with subjects whose cholesterol is not known."""
    data = pd.read_csv(HOME / "data/survey_nhanes.csv")
    want = R["table race 2"]
    design = ts.stat.survey_design(
        data["wt"], strata=data["stratum"], clusters=data["psu"], missing="keep"
    )
    two = data["race"] == 2
    one = pd.Series(1, index=data.index)
    size = ts.stat.survey_total(one, design, where=two)
    assert size.estimate == near(want["N"])
    count = ts.stat.survey_total(data["high_chol"], design, where=two)
    assert count.estimate == near(want["n high"])
    out = ts.stat.survey_design(
        data["wt"], strata=data["stratum"], clusters=data["psu"]
    )
    check(ts.stat.survey_proportion(data["high_chol"], out, where=two), want)
    found = ts.stat.survey_risk_difference(
        data["high_chol"], data["race"].where(data["race"] < 3), out, reference=1
    )
    assert 100 * found.estimate == near(want["difference"])
    assert 100 * found.conf_low == near(want["difference low"])
    assert 100 * found.conf_high == near(want["difference high"])
