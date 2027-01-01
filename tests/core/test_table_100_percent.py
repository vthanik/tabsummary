"""What 100 % is, with a condition of the row, and with one or two splits.

All expected numbers are counted with pandas, or by hand from ``table_data.py``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from scipy import stats
from table_data import (
    EVENTS,
    SUBJECTS,
    TERMS,
    n_percent,
    only_page,
    pilot,
    pilot_safety,
    row,
    rows,
    safety,
    stops,
)

import tabsummary as ts

ARMS = ["Placebo", "Low Dose", "High Dose"]


def of(count: int, out_of: int) -> str:
    """``4/72 (5.6)``, as a cell prints it if 100 % is not N."""
    if not out_of:
        return "0/0 (-)"
    if not count:
        return f"0/{out_of}"
    return n_percent(count, out_of).replace(" ", f"/{out_of} ", 1)


# ---- "row": the total over the treatments, or within each of them


def test_the_total_of_a_row_is_that_of_all_treatments_if_nothing_else_splits() -> None:
    people = pilot("adsl")
    people = people[people["SAFFL"] == "Y"]
    page = only_page(
        pilot_safety().table(total=True).add_count("SEX", percent_of="row")
    )
    for sex in "FM":
        own = people[people["SEX"] == sex]
        want = [of(int((own["TRT01A"] == arm).sum()), len(own)) for arm in ARMS]
        assert row(page, sex) == [*want, of(len(own), len(own))]
    assert row(page, "F")[0] == "53/143 (37.1)"
    said = "Percentages: 100 % is the total of the row over all values of TRT01A."
    assert said in page.notes


def test_both_ways_to_say_who_is_counted_give_the_same_total_of_a_row() -> None:
    whole = ts.table(SUBJECTS[SUBJECTS["safe"] == "Y"], id="id", columns="arm")
    one = only_page(whole.add_count("sex", percent_of="row"))
    other = only_page(safety().table().add_count("sex", percent_of="row"))
    assert row(one, "F") == row(other, "F")[::-1]  # Drug comes first there
    assert row(other, "F") == ["2/5 (40.0)", "3/5 (60.0)"]


def test_the_total_of_a_row_is_within_the_treatment_if_a_grade_splits_it() -> None:
    table = safety().table(
        EVENTS, columns=["arm", "grade"], per_subject={"grade": "highest"}
    )
    table = table.add_count("term", percent_of="row")
    page = only_page(table)
    # Headache: S01 has grade 2 and S03 grade 1
    assert row(page, "Headache")[:3] == ["1/2 (50.0)", "1/2 (50.0)", "0/2"]
    assert "100 % is the total of the row within each arm." in page.notes[-1]
    said = table.explain("Headache", "Placebo > 1").text
    assert "100 % is 2 subjects: the total of the row within each arm." in said


def test_explain_says_over_what_a_row_adds_up() -> None:
    said = safety().table().add_count("sex", percent_of="row").explain("F", "Drug").text
    assert "5 subjects: the total of the row over all values of arm." in said


def test_two_columns_of_treatments_add_up_within_the_outer_one() -> None:
    two = ts.subject_data(SUBJECTS, id="id", by=["arm", "sex"], where={"safe": "Y"})
    page = only_page(two.table().add_count("region", percent_of="row"))
    # Drug, Europe: S05 S07 are women and S08 is a man
    assert row(page, "Europe")[:2] == ["2/3 (66.7)", "1/3 (33.3)"]


def test_a_row_total_of_all_treatments_has_no_difference() -> None:
    table = safety().table().add_count("sex", percent_of="row")
    stops(lambda: table.add_comparison("difference (ci)", to="Placebo"), "row", "p-val")
    p = stats.chi2_contingency([[2, 2], [3, 2]], correction=False).pvalue
    assert row(only_page(table.add_comparison("p-value")), "sex")[-1] == f"{p:.3f}"


# ---- the condition of a row


def alt() -> pd.DataFrame:
    data = pilot("adlb")
    people = pilot("adsl")
    data = data[data["PARAMCD"] == "ALT"]
    return data.merge(
        people.loc[people["SAFFL"] == "Y", ["USUBJID", "TRT01A", "SEX"]], on="USUBJID"
    )


def subjects(data: pd.DataFrame) -> int:
    return int(data["USUBJID"].nunique())


@pytest.mark.parametrize("base", ["AVISIT", "with a record"])
@pytest.mark.parametrize("place", ["sections", "columns"])
def test_the_condition_of_a_row_does_not_filter_its_100_percent(
    base: str, place: str
) -> None:
    where: dict[str, Any] = {"sections": "AVISIT"}
    if place == "columns":
        where = {"columns": ["TRT01A", "AVISIT"], "per_subject": {"AVISIT": "each"}}
    visits = ["Week 8", "Week 16", "Week 24"]
    table = pilot_safety().table(
        pilot("adlb"), where={"PARAMCD": "ALT"}, percent_of=base,
        levels={"AVISIT": visits}, **where,
    )  # fmt: skip
    page = only_page(
        table.add_count(label="High", where={"ANRIND": "HIGH"}, stats="n/N (%)")
    )
    data = alt()

    def want(arm: str, visit: str) -> str:
        here = data[(data["TRT01A"] == arm) & (data["AVISIT"] == visit)]
        return of(subjects(here[here["ANRIND"] == "HIGH"]), subjects(here))

    if place == "sections":
        assert [cells for _, cells in page.rows] == [
            [want(arm, visit) for arm in ARMS] for visit in visits
        ]
    else:
        assert page.rows[0][1] == [want(arm, visit) for arm in ARMS for visit in visits]
    assert want("Placebo", "Week 8").startswith("4/72 (5.6)")


def test_a_row_condition_and_every_other_base() -> None:
    """Serious events in the terms: S01 has Rash and S06 has Headache."""
    table = safety().table(EVENTS)

    def cells(term: str, base: str) -> list[str]:
        page = only_page(
            table.add_count(
                "term", inside="class", where={"serious": "Y"}, percent_of=base
            )
        )
        return row(page, term)

    assert cells("Rash", "N") == ["1 (25.0)", "0"]
    # with this class: S01 S02 S03 | S05 S08, and S01 S03 S04 | S05 S06 S07
    assert cells("Rash", "class") == ["1/3 (33.3)", "0/2"]
    assert cells("Headache", "class") == ["0/3", "1/3 (33.3)"]
    assert cells("Allergy", "class") == ["1/3 (33.3)", "0/2"]
    # S09 has no event
    assert cells("Headache", "with a record") == ["0/4", "1/4 (25.0)"]
    # the row itself is what adds up: only its serious events
    assert cells("Headache", "row") == ["0/1", "1/1 (100)"]


def test_non_missing_are_those_with_a_value_among_what_the_row_counts() -> None:
    table = safety().table(EVENTS)
    table = table.add_count("related", where={"serious": "N"}, percent_of="non-missing")
    page = only_page(table)
    # not serious, with a known relation: S01 S02 S03 S04 | S05 S07 S08
    assert row(page, "NOT RELATED") == ["3/4 (75.0)", "2/3 (66.7)"]
    assert "the subjects with a value (serious: N)" in " ".join(page.notes)


def test_a_test_with_several_visits_is_100_percent_at_all_of_them() -> None:
    data = pilot("adlb")
    data = data[data["PARAMCD"].isin(["ALT", "CREAT"])]
    table = pilot_safety().table(
        data, sections=["PARAMCD", "AVISIT"], percent_of="PARAMCD",
        levels={"AVISIT": ["Week 8", "Week 24"]},
    )  # fmt: skip
    page = only_page(table.add_count(label="High", where={"ANRIND": "HIGH"}))
    people = pilot("adsl").query("SAFFL == 'Y'")[["USUBJID", "TRT01A"]]
    data = data.merge(people, on="USUBJID")
    want = []
    for test in ("ALT", "CREAT"):
        for visit in ("Week 8", "Week 24"):
            cells = []
            for arm in ARMS:
                whole = data[(data["PARAMCD"] == test) & (data["TRT01A"] == arm)]
                high = whole[(whole["AVISIT"] == visit) & (whole["ANRIND"] == "HIGH")]
                cells.append(of(subjects(high), subjects(whole)))
            want.append(cells)
    assert [cells for _, cells in page.rows if any(cells)] == want


def test_the_note_names_all_sections_of_the_100_percent() -> None:
    table = pilot_safety().table(
        pilot("adlb"), sections=["PARAMCD", "AVISIT"], percent_of="AVISIT"
    )
    page = only_page(table.add_count(label="High", where={"ANRIND": "HIGH"}))
    said = "the subjects with a record of the same PARAMCD and AVISIT."
    assert said in page.notes[-1]


def test_a_comparison_has_the_100_percent_of_the_cells() -> None:
    """At week 8: 4 of 72 with Placebo against 3 of 52 with High Dose, or so."""
    table = pilot_safety().table(
        pilot("adlb"), where={"PARAMCD": "ALT"}, sections="AVISIT", percent_of="AVISIT"
    )
    table = table.add_count(label="High", where={"ANRIND": "HIGH"})
    table = table.add_comparison("difference", "p-value", to="Placebo")
    data = alt()
    here = data[data["AVISIT"] == "Week 8"]
    n, whole = {}, {}
    for arm in ARMS:
        own = here[here["TRT01A"] == arm]
        n[arm], whole[arm] = subjects(own[own["ANRIND"] == "HIGH"]), subjects(own)
    cells = next(cells for label, cells in only_page(table).rows if label == "Week 8")
    said = 100 * (n["High Dose"] / whole["High Dose"] - n["Placebo"] / whole["Placebo"])
    assert f"{said:.1f}" in cells
    counts = [[n[arm], whole[arm] - n[arm]] for arm in ("High Dose", "Placebo")]
    p = stats.chi2_contingency(counts, correction=False).pvalue
    assert f"{p:.3f}" in cells


# ---- the row itself


def test_a_row_cannot_be_its_own_100_percent() -> None:
    births = pilot("births")
    table = ts.table(births, id="mother", columns="low_weight", percent_of="race")
    stops(lambda: table.add_count("race"), "race is the row itself", 'percent_of="row"')
    stops(
        lambda: safety().table(EVENTS).add_count(
            "term", inside="class", percent_of="term"
        ),
        "term is the row itself", "leave percent_of= out",
    )  # fmt: skip


def test_a_row_is_100_percent_for_its_columns_or_its_condition() -> None:
    """The shift from a grade, and the serious events of a term."""
    table = safety().table(EVENTS).add_count(
        "term", where={"serious": "Y"}, percent_of="term"
    )  # fmt: skip
    assert row(only_page(table), "Headache") == ["0/2", "1/3 (33.3)"]
    grades = safety().table(EVENTS, columns=["arm", "grade"], percent_of="term",
                            per_subject={"grade": "highest"})  # fmt: skip
    page = only_page(grades.add_count("term"))
    assert "1 (50.0)" in rows(page, "Headache")[0]
    # without a percentage nothing can be wrong
    only_page(safety().table(EVENTS, percent_of="term").add_count("term", stats="n"))
    assert {*TERMS} == {*EVENTS["term"]}
