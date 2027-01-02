"""Whole tables of the CDISC pilot study, and one of an article, number by number.

The laboratory values were calculated with R and SAS, those of the article with R. The
second half counts whole tables again with plain pandas. The data are public, but not
in this repository (``tests/tables/pilot.py``): without them these tests are skipped.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pilot import pilot
from reference import SEX
from table_data import heading, only_page, ordered, row, rows

import tabsummary as ts

ARMS = {
    "Placebo": "Placebo",
    "Low Dose": "Xanomeline Low Dose",
    "High Dose": "Xanomeline High Dose",
}


def safety(**words: Any) -> Any:
    said = {"id": "USUBJID", "by": "TRT01A", "levels": {"TRT01A": ARMS}}
    return ts.subject_data(pilot("adsl"), **(said | words))


def events(**words: Any) -> Any:
    return safety().table(pilot("adae"), where={"TRTEMFL": "Y"}, **words)


def cells(page: Any, name: str) -> list[str]:
    """The first row whose name is this text, and a statistic behind it."""
    found = [c for label, c in page.rows if label.strip() == name]
    return [*found[0]]


# ---- numbers of R and SAS


def week8(**words: Any) -> Any:
    lab = pilot("adlbc")
    lab = lab[lab["PARAMCD"].isin(["ALT", "K"])]
    lab = lab[lab["AVISIT"].str.strip() == "Week 8"]
    return safety().table(lab, **words)


def test_two_laboratory_tests() -> None:
    table = week8(row_groups="PARAMCD").add_summary(
        "AVAL", stats=["n", "mean (sd)", "geometric mean", "median (min, max)"]
    )
    page = only_page(table)
    potassium, alt = [[*c] for c in rows(page, "Mean (SD)")]
    assert alt[:2] == ["16.7 (9.34)", "17.6 (7.86)"]
    assert potassium[0] == "4.18 (0.372)"
    assert [*rows(page, "n")[1]] == ["72", "60", "56"]
    exact = only_page(table.precision(".3g"))
    assert [*rows(exact, "Geometric mean")[1]] == ["15.0", "16.1", "19.9"]
    assert rows(exact, "Mean (SD)")[1][2] == "22.8 (17.5)"
    middle = [*rows(only_page(table.precision(".2f")), "Median (Min, Max)")[0]]
    assert middle == ["4.10 (3.50, 5.10)", "4.30 (3.40, 5.30)", "4.30 (3.50, 5.40)"]
    other = only_page(table.precision(".1f", rows={"PARAMCD": "K"}))
    assert rows(other, "Mean (SD)")[0][0] == "4.2 (0.4)"
    assert rows(other, "Mean (SD)")[1][0] == "16.7 (9.34)"


def test_geometric_statistics_of_r() -> None:
    table = week8(row_groups="PARAMCD").add_summary(
        "AVAL",
        where={"PARAMCD": "ALT"},
        stats=["cv", "geometric mean (ci)", "geometric sd", "geometric cv"],
    )
    found = [[*c] for _, c in only_page(table.precision(".3g")).rows if any(c)]
    assert found == [
        ["55.9", "44.6", "76.8"],
        ["15.0 (13.6, 16.7)", "16.1 (14.4, 18.1)", "19.9 (17.5, 22.5)"],
        ["1.55", "1.54", "1.59"],
        ["45.8", "45.4", "49.0"],
    ]


def test_the_journal_table_of_the_lung_cancer_data() -> None:
    """Checked in R: t test, Wilcoxon test and chi-square test."""
    data = pytest.importorskip("lifelines.datasets").load_lung()
    data = data.rename(columns={"wt.loss": "loss", "ph.ecog": "ecog"})
    levels = SEX | {"ecog": {"ECOG 2 or more": ">=2"}}
    table = ts.table(data, one_row_per_subject=True, columns="sex", levels=levels)
    table = table.add_summary("age", stats="mean (sd)")
    table = table.add_summary("loss", stats=["median (q1, q3)", "missing"])
    table = table.add_count("ecog", denominator="with_value", stats="n/N (%)")
    table = table.add_comparison("p-value").precision(sd=".1f", percent=".0%", p=".2f")
    page = only_page(table)
    found = [[*c] for _, c in page.rows if any(c)]
    assert found[0] == ["63.3 (9.1)", "61.1 (8.8)", "0.06"]
    assert found[1] == ["", "", "0.03"]  # of the two rows below it
    assert found[2][:2] == ["8.0 (0.5, 19.0)", "4.0 (0.0, 11.0)"]
    assert found[3][:2] == ["10", "4"]
    assert found[4] == ["30/137 (22%)", "21/90 (23%)", "0.80"]


# ---- events: numbers of the printed tables


def test_the_highest_severity_adds_up_to_any_event() -> None:
    levels = {"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}}
    order = {"AESEV": ["MILD", "MODERATE", "SEVERE"]}
    table = events(per_subject=order, levels=levels).add_count(rows="Any event")
    page = only_page(table.add_count("AESEV", label=False))
    assert [cells(page, n) for n in ("Any event", "Mild", "Moderate", "Severe")] == [
        ["65 (75.6)", "77 (91.7)", "76 (90.5)"],
        ["36 (41.9)", "19 (22.6)", "22 (26.2)"],
        ["24 (27.9)", "42 (50.0)", "46 (54.8)"],
        ["5 (5.8)", "16 (19.0)", "8 (9.5)"],
    ]
    table = events(per_subject=order, levels=levels)
    table = table.add_count("AESEV", inside="AEDECOD", where={"AEDECOD": "PRURITUS"})
    page = only_page(table)
    assert [cells(page, n) for n in ("PRURITUS", "Mild", "Moderate", "Severe")] == [
        ["8 (9.3)", "21 (25.0)", "26 (31.0)"],
        ["7 (8.1)", "9 (10.7)", "17 (20.2)"],
        ["1 (1.2)", "11 (13.1)", "9 (10.7)"],
        ["0", "1 (1.2)", "0"],
    ]


def test_events_beside_subjects_and_percent_of_those_with_an_event() -> None:
    page = only_page(events().add_count("AEDECOD", stats="n (%) [events]"))
    assert row(page, "PRURITUS") == ["8 (9.3) [11]", "21 (25.0) [31]", "26 (31.0) [38]"]
    assert row(page, "HYPERHIDROSIS") == ["2 (2.3) [2]", "4 (4.8) [5]", "8 (9.5) [10]"]
    table = events(denominator="with_record")
    page = only_page(table.add_count("AEDECOD"))
    assert row(page, "PRURITUS") == ["8 (12.3)", "21 (27.3)", "26 (34.2)"]
    page = only_page(table.add_count("AEDECOD", stats="n/N (%)"))
    assert row(page, "PRURITUS") == ["8/65 (12.3)", "21/77 (27.3)", "26/76 (34.2)"]


def test_an_empty_answer_can_count() -> None:
    table = events().add_count(
        rows={
            "With": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
            "Without": {"AEREL": ["PROBABLE", "POSSIBLE"]},
        }
    )
    assert row(only_page(table), "With")[1].startswith("73 ")
    assert row(only_page(table), "Without")[1].startswith("72 ")


# ---- counted again with plain pandas


def again() -> pd.DataFrame:
    """The treated events with the treatment of the subject data."""
    people = pilot("adsl")[["USUBJID", "TRT01A"]]
    found = pilot("adae").drop(columns="TRT01A", errors="ignore").merge(people)
    found = found[found["TRTEMFL"] == "Y"]
    names = {value: name for name, value in ARMS.items()}
    return found.assign(ARM=found["TRT01A"].map(names))


@pytest.mark.parametrize("sort", ["frequency", "High Dose", None])
def test_the_order_of_all_rows(sort: str | None) -> None:
    """Classes, then terms: the most frequent first, equal ones from A to Z."""
    table = events().add_count("AEDECOD", inside="AEBODSYS", **ordered(sort))
    data = again()
    if sort in ARMS:
        size = data[data["ARM"] == sort].groupby
    elif sort:
        size = data.groupby
    else:
        size = data[:0].groupby
    classes = size("AEBODSYS")["USUBJID"].nunique()
    terms = size(["AEBODSYS", "AEDECOD"])["USUBJID"].nunique()
    want = []
    for body in sorted({*data["AEBODSYS"]}, key=lambda b: (-classes.get(b, 0), b)):
        inside = {*data.loc[data["AEBODSYS"] == body, "AEDECOD"]}
        below = sorted(inside, key=lambda t: (-terms.get((body, t), 0), t))
        want += [body, *below]
    assert [label.strip() for label, _ in only_page(table).rows if label] == want
    assert len(want) > 200


def test_every_number_of_the_demographics() -> None:
    adsl = pilot("adsl")
    columns = ["AGE", "HEIGHTBL", "WEIGHTBL", "BMIBL", "MMSETOT", "EDUCLVL"]
    numbers = safety().table().add_summary(*columns).numbers
    for (column, group), part in numbers.groupby(["column", "group"]):
        values = adsl.loc[adsl["TRT01A"] == ARMS[group], column].dropna()
        want = {
            "n": len(values), "mean": values.mean(), "sd": values.std(),
            "median": np.median(values), "min": values.min(), "max": values.max(),
        }  # fmt: skip
        got = dict(zip(part["statistic"], part["value"], strict=True))
        assert got == pytest.approx(want, rel=1e-12), (column, group)
    assert numbers["column"].nunique() == len(columns)


# ---- names and engines


def whole(name: Any, subjects: Any, records: Any) -> list[Any]:
    """Two tables, with the names that ``name`` makes of those of the standard."""
    study = ts.subject_data(
        subjects, id=name("USUBJID"), by=name("TRT01A"),
        levels={name("TRT01A"): ARMS},
    )  # fmt: skip
    first = study.table(total=True, labels={name("AGE"): "Age", name("RACE"): "Race"})
    first = first.add_summary(name("AGE")).add_count(name("RACE"))
    second = study.table(records, where={name("TRTEMFL"): "Y"})
    second = second.add_count(rows="Any event", stats="n (%) [events]")
    second = second.add_count(name("AEDECOD"), inside=name("AEBODSYS"), label=False,
                              stats="n (%) [events]")  # fmt: skip
    second = second.add_comparison("p-value")
    return [[(a, [*b]) for a, b in only_page(t).rows] for t in (first, second)]


def test_other_column_names_give_the_same_tables() -> None:
    """No name of a standard means anything to the program."""
    adsl, adae = pilot("adsl"), pilot("adae")
    other = {c: f"my_{c}" for c in [*adsl, *adae]}  # RACE keeps its number, RACEN
    here = whole(str, adsl, adae)
    there = whole(
        other.__getitem__, adsl.rename(columns=other), adae.rename(columns=other)
    )
    assert here == there
    assert len(here[1]) > 200


def test_pandas_and_polars_print_the_same() -> None:
    adsl, adae = pilot("adsl"), pilot("adae")
    here = whole(str, adsl, adae)
    assert here == whole(str, pl.from_pandas(adsl), pl.from_pandas(adae))


def test_a_column_of_the_subjects_can_be_the_treatment() -> None:
    dose = {"Placebo": "0 mg", "Xanomeline Low Dose": "54 mg"}
    adsl = pilot("adsl")
    adsl = adsl.assign(DOSGRP=adsl["TRT01A"].map(dose).fillna("81 mg"))
    study = ts.subject_data(adsl, id="USUBJID", by="DOSGRP")
    page = only_page(study.table(pilot("adae"), where={"TRTEMFL": "Y"})
                     .add_count("AEDECOD"))  # fmt: skip
    assert [heading(c)[0] for c in page.columns] == ["0 mg", "54 mg", "81 mg"]
    assert row(page, "PRURITUS") == ["8 (9.3)", "21 (25.0)", "26 (31.0)"]
    assert row(page, "ERYTHEMA") == ["8 (9.3)", "14 (16.7)", "14 (16.7)"]
