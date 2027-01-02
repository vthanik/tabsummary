"""What new users met: groups that share subjects, empty groups, names and mistakes.

The numbers are by hand, from R as the test says, or those of the same table without
the odd group.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from make import PEOPLE
from table_data import n_of, only_page, row, stops

import tabsummary as ts


def frame(**columns: Any) -> pd.DataFrame:
    return pd.DataFrame(columns)


def by_arm(data: Any, **words: Any) -> Any:
    return ts.table(data, one_row_per_subject=True, columns="arm", **words)


def p_values(table: Any) -> list[float]:
    found = table.numbers
    return [*found.loc[found["kind"] == "p-value", "value"]]


def notes(table: Any) -> str:
    return " ".join(only_page(table).notes)


# ---- a test needs groups and rows that do not share subjects


def test_no_test_between_columns_that_share_subjects() -> None:
    data = frame(grade=[0, 0, 1, 1, 2, 2], age=[50, 61, 58, 70, 66, 49])
    levels = {"grade": {"0 or 1": [0, 1], "0": 0, "1": 1, "2": 2}}
    table = ts.table(data, one_row_per_subject=True, columns="grade", levels=levels)
    table = table.add_summary("age", stats="mean")
    stops(lambda: table.add_comparison("p-value", reference="0 or 1"), "0 or 1")
    page = only_page(table.add_comparison("p-value"))
    alone = ts.table(data, one_row_per_subject=True, columns="grade").add_summary(
        "age", stats="mean"
    )
    want = only_page(alone.add_comparison("p-value"))
    assert row(page, "age")[-1] == row(want, "age")[-1]  # of 0, 1 and 2


def test_no_chi_square_test_of_rows_that_share_subjects() -> None:
    data = frame(arm=list("AAAABBBB"), grade=[0, 0, 1, 2, 1, 2, 2, 2])
    levels = {"grade": {"Any": [0, 1, 2], "1 or 2": [1, 2]}}
    table = by_arm(data, levels=levels).add_count("grade")
    table = table.add_comparison("p-value", each="variable")
    with pytest.raises(ts.InputError, match='2 subjects of grade are only in "Any"'):
        str(table)


# ---- an empty group


def test_an_empty_group_does_not_take_the_test_away() -> None:
    data = frame(
        arm=pd.Categorical([*"AAABBBBB"], ["A", "B", "Not used"]),
        age=[50, 61, 58, 70, 66, 49, 71, 72], sex=[*"FFMMMFMM"],
        ill=[1, 0, 1, 0, 0, 0, 1, 1],
    )  # fmt: skip

    def tested(own: pd.DataFrame) -> Any:
        table = by_arm(own).add_summary("age").add_count("sex")
        table = table.add_count(rows="Ill", where={"ill": 1})
        return table.add_comparison("p-value")

    want = p_values(tested(data.assign(arm=data["arm"].astype(str))))
    assert len(want) == 3
    assert p_values(tested(data)) == pytest.approx(want)
    assert "Not used" in notes(tested(data))


def test_a_group_without_a_value_is_named() -> None:
    data = frame(arm=[*"AAABBBCC"], age=[50, 61, 58, 70, 66, 49, None, None])
    table = by_arm(data).add_summary("age").add_comparison("p-value")
    two = by_arm(data[:6]).add_summary("age").add_comparison("p-value")
    assert len(p_values(table)) == 1
    # Three columns ask for the analysis of variance: it is the t test with one
    # variance, squared
    pooled = by_arm(data[:6]).add_summary("age")
    pooled = pooled.add_comparison("p-value", tests="anova")
    assert p_values(table)[0] in (
        pytest.approx(p_values(two)[0]), pytest.approx(p_values(pooled)[0]),
    )  # fmt: skip
    assert "no values" in notes(table) and "C" in notes(table)


def test_one_subject_in_one_of_three_groups() -> None:
    """R: ``anova(lm(age ~ arm))``, F = 0.2272 on 2 and 3 degrees of freedom."""
    data = frame(arm=[*"AABBBC"], age=[50.0, 61, 70, 66, 49, 58])
    table = by_arm(data).add_summary("age").add_comparison("p-value")
    assert p_values(table) == [pytest.approx(0.8093, abs=5e-5)]


def test_an_empty_group_in_the_log_rank_test() -> None:
    data = frame(
        arm=pd.Categorical([*"AAABBB"], [*"ABC"]), time=[1, 2, 5, 3, 7, 9], died=[1] * 6
    )

    def p(own: pd.DataFrame) -> list[float]:
        table = by_arm(own).add_survival(
            time="time", time_unit="days", event={"died": 1}
        )
        return p_values(table.add_comparison("p-value"))

    want = p(data.assign(arm=data["arm"].astype(str)))
    assert p(data) == pytest.approx(want)
    assert len(want) == 1


def test_one_group_only_is_named() -> None:
    table = by_arm(frame(arm=[*"AA"], age=[50, 60])).add_summary("age")
    stops(lambda: table.add_comparison("p-value"), "'A'")


# ---- notes


def test_small_expected_counts_name_their_column() -> None:
    data = frame(
        arm=[*"AB"] * 40, sex=["F", "F", "M", "M"] * 20, rare=["y"] + ["n"] * 79
    )
    table = by_arm(data).add_count("sex", "rare").add_comparison("p-value")
    (note,) = [n for n in only_page(table).notes if "expected count" in n]
    assert "rare" in note.lower() and "sex" not in note.lower()


def test_a_row_that_does_not_print_is_told_for_the_shown_subjects_only() -> None:
    data = frame(arm=["A", "A", "B", None, None], grade=[1, 2, 2, 2, 2])
    table = ts.subject_data(data[:3], one_row_per_subject=True, by="arm").table(
        levels={"grade": [1]}
    )
    said = notes(table.add_count("grade"))
    assert "2 subjects" in said and "(2)" in said


def test_everybody_has_the_event() -> None:
    data = frame(ill=[1, 1, 1], age=[50, 60, 70])
    table = ts.table(data, one_row_per_subject=True).add_model(
        "logistic", event={"ill": 1}, predictors="age", classes=[]
    )
    assert "all of the subjects have the event" in notes(table)
    assert "separation" not in notes(table)


# ---- levels= and yes or no


@pytest.mark.parametrize(
    ("levels", "call"),
    [
        ({"arm": {1: "Drug", 2: "Placebo"}}, "{'Drug': 1, 'Placebo': 2}"),
        ({"sex": {"F": "Women", "M": "Men"}}, "{'Women': 'F', 'Men': 'M'}"),
    ],
)
def test_levels_the_wrong_way_round(levels: Any, call: str) -> None:
    data = frame(arm=[1, 1, 2, 2], sex=[*"FMFM"])
    with pytest.raises(ts.InputError) as error:
        _ = by_arm(data, levels=levels).add_count("sex").pages
    assert "your text stands first" in str(error.value)
    assert call in str(error.value)


@pytest.mark.parametrize(
    ("values", "want", "text"),
    [
        ([True, False], "Yes", "smokes holds True and False, not 'Yes'"),
        ([True, False], "True", "smokes holds True and False, not 'True'"),
        ([True, False], 1, "smokes holds True and False, not 1"),
        ([1, 0], True, "smokes holds 1 and 0, not True"),
    ],
)
def test_true_is_not_a_text(values: Any, want: Any, text: str) -> None:
    table = ts.table(frame(smokes=values), one_row_per_subject=True)
    stops(lambda: table.add_count(rows="Smokes", where={"smokes": want}), text)


# ---- names


def test_treatments_that_are_numbers_or_have_a_space_behind_the_name() -> None:
    data = frame(arm=[1, 1, 2, 2], age=[50, 60, 70, 81])
    table = by_arm(data).add_summary("age", stats="mean")
    assert row(only_page(table), "age") == ["55.0", "75.5"]
    page = only_page(table.add_comparison("difference (ci)", reference="1"))
    assert row(page, "age")[2].startswith("20.5 (")
    spaces = frame(arm=["A", "A ", "B", " B"], age=[1, 2, 3, 4])
    page = only_page(by_arm(spaces).add_summary("age", stats="n"))
    assert row(page, "age") == ["2", "2"]


def test_a_later_change_of_the_data_does_not_reach_the_table() -> None:
    own = PEOPLE.copy()
    table = ts.subject_data(own, id="id", by="arm").table().add_count("sex")
    own["sex"] = "F"
    assert row(only_page(table), "M") == ["2 (50.0)", "2 (50.0)"]


# ---- who is counted


def test_planned_and_actual_treatment_give_other_tables() -> None:
    """The public CDISC pilot study as pharmaverseadam has it: 12 subjects were
    planned for the high dose and got the low dose. The counts are from its data."""
    high, low = "High Dose", "Low Dose"
    kinds = [
        # planned, actual, subjects, of them with pruritus
        ("Placebo", "Placebo", 86, 8),
        (low, low, 84, 21),
        (high, high, 72, 25),
        (high, low, 12, 0),
    ]
    people = pd.DataFrame(
        [
            {"TRT01P": planned, "TRT01A": actual, "itches": i < itch}
            for planned, actual, count, itch in kinds
            for i in range(count)
        ]
    ).assign(USUBJID=lambda d: range(len(d)))
    events = people[people["itches"]].assign(AEDECOD="PRURITUS")
    want = {
        "TRT01A": ([86, 96, 72], ["8 (9.3)", "21 (21.9)", "25 (34.7)"]),
        "TRT01P": ([86, 84, 84], ["8 (9.3)", "21 (25.0)", "25 (29.8)"]),
    }
    for by, (subjects, cells) in want.items():
        order = {by: ["Placebo", low, high]}
        safety = ts.subject_data(people, id="USUBJID", by=by, levels=order)
        page = only_page(safety.table(events).add_count("AEDECOD"))
        assert row(page, "PRURITUS") == cells
        assert [*n_of(page).values()] == subjects
