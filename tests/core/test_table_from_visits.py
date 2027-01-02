"""Values at each visit: the printed report of the CDISC pilot study, and small cases.

The laboratory values are typed from table 14-6.01 of the report and the blood pressure
from table 14-7.01. The differences at a visit come from ``t.test()`` of R and from
statsmodels. The data of the study are public, but not in this repository
(``tests/tables/pilot.py``): without them these tests are skipped.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
import statsmodels.formula.api as smf
from pilot import ARMS, pilot
from table_data import cell, full_rows, only_page, row, stops

import tabsummary as ts

# n, mean and SD of the value, mean and SD of the change, for three treatments
ALT = """
0   86 17.6  9.22                82 18.0  8.72             84 19.2 10.05
2   83 18.0 12.53  0.2  7.90     80 20.9 10.55  2.8 8.18   78 21.0  8.87  1.6  6.83
4   79 18.7 12.91  0.7  8.66     72 17.5  7.66 -0.7 5.08   72 21.3  9.51  2.1  7.08
6   73 17.0  9.92 -0.3  7.78     62 17.0  7.98 -0.8 4.87   66 21.2  9.49  1.6  6.11
8   72 16.7  9.34 -1.1  5.05     60 17.6  7.86  0.2 5.45   56 22.8 17.49  3.2 17.24
12  67 18.0  9.16  0.0  8.07     51 18.5 12.68  0.1 9.27   50 21.0 10.18  0.7  8.74
16  68 17.1  7.39 -0.8  7.94     42 17.3  7.51  0.7 5.80   37 19.6  7.61 -0.3  7.58
20  65 16.1  6.56 -1.9  7.49     30 16.7  6.33  0.9 4.77   31 19.6  6.82 -0.3  8.63
24  57 17.9 15.61 -0.3 16.62     26 18.2  9.17  1.6 5.66   30 21.0  8.70  0.2  8.25
26  57 16.0  5.98 -2.1  7.70     25 17.8  9.51  1.5 6.26   27 18.9  7.02 -2.0  7.01
99  84 18.1 16.74  0.4 15.40     82 18.3  8.26  0.3 7.25   80 19.5  7.44  0.1  8.08
"""


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_laboratory_values_of_the_report(engine: str) -> None:
    """Table 14-6.01, alanine aminotransferase at 11 visits."""
    want = {int(w): x for w, *x in (line.split() for line in ALT.split("\n") if line)}
    study = ts.subject_data(
        pilot("adsl", engine), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    made = study.table(
        pilot("adlbc", engine), row_groups="AVISITN",
        where={"PARAMCD": "ALT", "AVISITN": [*want]},
    )  # fmt: skip
    made = made.add_summary("AVAL", "CHG", stats=["n", "mean", "sd"])
    numbers = made.precision(mean=".1f", sd=".2f").numbers
    each = numbers.to_dict("records") if engine == "pandas" else numbers.to_dicts()
    names = ("within", "group", "column", "statistic")
    texts = {tuple(r[k] for k in names): r["text"] for r in each}
    for week, values in want.items():
        cells = [("AVAL", "n"), ("AVAL", "mean"), ("AVAL", "sd")]
        cells += [("CHG", "mean"), ("CHG", "sd")] if week else []
        ours = [texts[f"AVISITN = {week}", arm, *one] for arm in ARMS for one in cells]
        assert [*map(float, ours)] == [*map(float, values)], week


def test_blood_pressure_needs_the_position() -> None:
    """Table 14-7.01. Three positions at a visit are three values of a subject."""
    study = ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    place = {"where": {"PARAMCD": "SYSBP", "AVISIT": "Week 24"}}
    stops(
        lambda: study.table(pilot("advs"), **place).add_summary("AVAL"),
        "has 3 values of AVAL", "row_groups=",
    )  # fmt: skip
    table = study.table(pilot("advs"), row_groups="ATPT", **place)
    table = table.add_summary("AVAL", stats="n, mean, sd, median, min, max")
    table = table.precision(mean=".1f", sd=".2f", median=".1f", min=".1f", max=".1f")
    lying = row(only_page(table), "AFTER LYING DOWN FOR 5 MINUTES")
    assert lying[0] == "59, 135.8, 17.30, 131.0, 100.0, 180.0"


# ---- a comparison at each visit

LAB = pd.DataFrame(
    {
        "who": [1, 1, 2, 2, 3, 3, 4],
        "arm": list("AAAABBB"),
        "week": [0, 4, 0, 4, 0, 4, 0],
        "x": [5.0, 7, 6, 9, 5, 6, 8],
        "answer": ["CR", "PR", "PR", None, "CR", "CR", "PR"],
    }
)


def visits(data: Any = LAB, **words: Any) -> Any:
    said = {"id": "who", "columns": "arm", "row_groups": "week"}
    return ts.table(data, **(said | words))


def test_a_difference_at_a_visit_and_one_value_at_the_next() -> None:
    """R: t.test(c(5, 8), c(5, 6)). At week 4 group B has one value."""
    table = visits().add_summary("x", stats="mean")
    page = only_page(table.add_comparison("difference (ci)", "p-value", reference="A"))
    assert full_rows(page) == [
        ["5.5", "6.5", "1.0 (-12.3, 14.3)", "0.625"], ["8.0", "6.0", "NE", "NE"],
    ]  # fmt: skip


def test_an_answer_has_the_subjects_with_an_answer_at_that_visit_as_100_percent() -> (
    None
):
    page = only_page(
        visits(denominator="with_value").add_count("answer", stats="n/N (%)")
    )
    assert [cells for _, cells in page.rows if any(cells)] == [
        ["1/2 (50.0)", "1/2 (50.0)"], ["1/2 (50.0)", "1/2 (50.0)"],
        ["0/1", "1/1 (100)"], ["1/1 (100)", "0/1"],
    ]  # fmt: skip


START = pd.DataFrame(
    {
        "who": [*range(12)] * 2,
        "arm": [*"AAAABBBBCCCC"] * 2,
        "week": [0] * 12 + [4] * 12,
        "base": [5.0, 7, 6, 9, 5, 6, 8, 4, 3, 7, 8, 5] * 2,
        "change": [None] * 12 + [1.0, 3, 2, 4, 0, 1, 3, 2, 5, 6, 4, 7],
    }
)


def adjusted(data: pd.DataFrame, **words: Any) -> Any:
    table = visits(data, **words).add_summary("change", stats="mean")
    return table.add_comparison("difference (ci)", reference="A", covariates="base")


@pytest.mark.parametrize("gone", [None, "B"])
def test_an_adjusted_difference_at_a_visit(gone: str | None) -> None:
    """Analysis of covariance of statsmodels. Nobody has a change at the start."""
    data = START.assign(change=START["change"].mask(START["arm"] == gone))
    rows = data[data["change"].notna()]
    fit = smf.ols("change ~ C(arm) + base", rows).fit()
    found = adjusted(data).numbers
    found = found[found["statistic"].str.startswith("difference")]
    assert set(found["within"]) == {"week = 4"}
    for arm in {"B", "C"} - {gone}:
        own = found[found["group"] == arm].set_index("statistic")["value"]
        name = f"C(arm)[T.{arm}]"
        assert own["difference"] == pytest.approx(fit.params[name])
        limits = own[["difference ci low", "difference ci high"]]
        assert [*limits] == pytest.approx([*fit.conf_int().loc[name]])


@pytest.mark.parametrize(("gone", "count"), [("A", 2), ("B", 1)])
def test_a_treatment_without_values_has_no_adjusted_difference(
    gone: str, count: int
) -> None:
    data = START.assign(change=START["change"].mask(START["arm"] == gone))
    page = only_page(adjusted(data, where={"week": 4}))
    assert full_rows(page)[0][3:].count("NE") == count
    said = [note for note in page.notes if note.startswith("Difference in means")]
    assert bool(said) == (gone == "B")  # no model, no word about one
    assert not any(":  for" in note for note in page.notes)


def test_a_visit_where_all_changes_are_equal_has_no_interval() -> None:
    late = START.iloc[12:].assign(week=8, change=[2.0, 5, 1, 6, 1, 3, 2, 4, 4, 9, 5, 6])
    early = START.iloc[:12].assign(change=0.0)
    data = pd.concat([early, START.iloc[12:], late])
    table = visits(data).add_summary("change", stats="mean")
    table = table.add_comparison("difference (ci)", reference="A", covariates="base")
    shown = full_rows(only_page(table))
    assert shown[0][3:] == ["0.0 (NE)", "0.0 (NE)"]
    assert "NE" not in shown[1][3:] + shown[2][3:]


# ---- one value of a subject at each visit


def test_two_values_at_a_visit_stop() -> None:
    twice = pd.concat([LAB.assign(hour="pre"), LAB.assign(hour="post")])
    for data in (twice, pd.concat([LAB, LAB])):
        stops(
            lambda data=data: visits(data).add_summary("x"),
            "subject 1 has 2 values of x", "week = 0", "row_groups=",
        )  # fmt: skip
    page = only_page(
        visits(twice, row_groups=["week", "hour"]).add_summary("x", stats="n")
    )
    assert full_rows(page) == [["2", "2"], ["2", "2"], ["2", "1"], ["2", "1"]]


def test_an_empty_record_beside_a_value_is_no_second_value() -> None:
    data = pd.concat([LAB, LAB], ignore_index=True)
    data["x"] = data["x"].where(data.index < len(LAB))
    page = only_page(visits(data).add_summary("x", stats="n"))
    assert full_rows(page) == [["2", "2"], ["2", "1"]]


@pytest.mark.parametrize("empty", [None, ""])
def test_a_visit_without_a_time_point_keeps_its_records(empty: str | None) -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2] * 4,
            "visit": ["Base"] * 2 + ["Day 1"] * 6,
            "hour": [empty] * 4 + ["1 h", "1 h", "2 h", "2 h"],
            "x": [1.0, 3, 2, 4, 3, 5, 4, 6],
        }
    )
    table = ts.table(data, id="id", row_groups=["visit", "hour"])
    page = only_page(table.add_summary("x", stats="mean"))
    assert sorted(c for (c,) in full_rows(page)) == ["2.0", "3.0", "4.0", "5.0"]


def test_subjects_with_two_treatments_at_each_visit() -> None:
    """A crossover by hand: each mean has the values of its own treatment."""
    cross = pd.DataFrame(
        {
            "who": [1, 1, 1, 1, 2, 2, 2, 2, 3, 3],
            "arm": list("AABBBBAAAA"),
            "week": [0, 1] * 5,
            "x": [1, 2, 3, 4, 2, 3, 1, 5, 2, 2],
        }
    )
    page = only_page(visits(cross).add_summary("x", stats=["n", "mean"]))
    assert full_rows(page) == [["3", "2"], ["1.3", "2.5"], ["3", "2"], ["3.0", "3.5"]]
    stops(lambda: visits(cross, total=True).add_summary("x"), "has 2 values")


def test_periods_beside_the_dose() -> None:
    """Four values by hand, with two headings above each other."""
    data = pd.DataFrame(
        {"id": [1, 1, 2, 2], "period": [1, 2, 2, 1], "dose": ["low", "high"] * 2,
         "x": [1.0, 200, 3, 400]}
    )  # fmt: skip
    table = ts.table(data, id="id", columns=["period", "dose"])
    page = only_page(table.add_summary("x", stats="mean"))
    for period, dose, x in [("1", "low", 1), ("1", "high", 400), ("2", "low", 3),
                            ("2", "high", 200)]:  # fmt: skip
        assert cell(page, "x", period, dose) == f"{x}.0"
