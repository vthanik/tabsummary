"""What a new user met: tables that were wrong in silence, and messages of no help."""

from __future__ import annotations

import doctest
from types import FunctionType
from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts


def people(**columns: Any) -> pd.DataFrame:
    return pd.DataFrame(columns)


# ---- a test needs groups and lines that do not share subjects


def test_no_test_between_groups_that_share_subjects() -> None:
    data = people(grade=[0, 0, 1, 1, 2, 2], age=[50, 61, 58, 70, 66, 49])
    levels = {"grade": {"0 or 1": [0, 1], "1 or 2": [1, 2]}}
    table = ts.summary(data, "age", by="grade", levels=levels)
    with pytest.raises(ts.InputError, match="'0 or 1' and '1 or 2' share subjects"):
        str(table.p_values())


def test_no_chi_square_test_of_lines_that_share_subjects() -> None:
    data = people(arm=list("AAAABBBB"), grade=[0, 0, 1, 2, 1, 2, 2, 2])
    levels = {"grade": {"0 or 1": [0, 1], "1 or 2": [1, 2]}}
    table = ts.summary(data, {"grade": "Grade"}, by="arm", levels=levels).p_values()
    assert table.tables["tests"]["p_value"].isna().all()
    assert "Grade: not tested, because its rows share subjects." in table.notes


# ---- an empty group


def test_an_empty_group_does_not_take_the_test_away() -> None:
    data = people(
        arm=pd.Categorical([*"AAABBBBB"], ["A", "B", "Not used"]),
        age=[50, 61, 58, 70, 66, 49, 71, 72],
        sex=[*"FFMMMFMM"],
        ill=[1, 0, 1, 0, 0, 0, 1, 1],
    )
    words: dict[str, Any] = {"by": "arm", "flags": {"Ill": {"ill": 1}}}
    whole = ts.summary(data, ["age", "sex"], **words).p_values()
    alone = data.assign(arm=data["arm"].astype(str))
    want = ts.summary(alone, ["age", "sex"], **words).p_values().tables["tests"]
    assert want["p_value"].notna().all()
    assert whole.tables["tests"]["p_value"].tolist() == want["p_value"].tolist()
    assert "Excluded from the tests (no subjects): Not used." in whole.notes


def test_a_group_without_a_value_is_named() -> None:
    data = people(
        arm=[*"AAABBBCC"], age=[50, 61, 58, 70, 66, 49, None, None], x=range(8)
    )
    table = ts.summary(data, {"age": "Age", "x": "X"}, by="arm").p_values()
    assert table.tables["tests"]["p_value"].notna().all()
    assert "Age: excluded from the test (no values): C." in table.notes


def test_one_subject_in_one_of_three_groups() -> None:
    # R: anova(lm(age ~ arm)), F = 0.2272 on 2 and 3 degrees of freedom
    data = people(arm=[*"AABBBC"], age=[50.0, 61, 70, 66, 49, 58])
    table = ts.summary(data, "age", by="arm").p_values()
    assert table.tables["tests"]["p_value"][0] == pytest.approx(0.8093, abs=5e-5)


def test_an_empty_group_in_the_log_rank_test() -> None:
    data = people(
        arm=pd.Categorical([*"AAABBB"], [*"ABC"]), time=[1, 2, 5, 3, 7, 9], died=[1] * 6
    )
    words: dict[str, Any] = {"time": "time", "event": {"died": 1}, "by": "arm"}
    found = ts.survival(data, **words).p_values().tables["tests"]
    want = ts.survival(data.assign(arm=data["arm"].astype(str)), **words)
    assert (
        found["p_value"].tolist() == want.p_values().tables["tests"]["p_value"].tolist()
    )


# ---- notes that say what they are about


def test_the_note_on_small_counts_names_the_column() -> None:
    data = people(
        arm=[*"AB"] * 40, sex=["F", "F", "M", "M"] * 20, rare=["y"] + ["n"] * 79
    )
    table = ts.summary(data, {"sex": "Sex", "rare": "Rare"}, by="arm").p_values()
    assert (
        "Rare: more than 20% of the cells have an expected count below 5; "
        "an exact test may be more appropriate." in table.notes
    )


def test_no_note_says_not_possible_beside_a_test_of_the_same_name() -> None:
    data = people(
        id=[*"abcdefgh"] * 2,
        arm=[*"AAAABBBB"] * 2,
        week=[1] * 8 + [2] * 8,
        x=[1.0, 2, 4, 3, 5, 6, 8, 9] + [None] * 8,
    )
    table = ts.over_time(data, "x", time="week", by="arm", id="id").p_values()
    assert not any("p-value: not estimable" in note for note in table.notes)
    assert any("Welch" in note for note in table.notes)


def test_rows_not_shown_are_those_of_the_groups() -> None:
    data = people(arm=["A", "A", "B", None, None], grade=[1, 2, 2, 2, 2])
    table = ts.summary(data, {"grade": "Grade"}, by="arm", levels={"grade": [1]})
    assert "Not shown: 2 rows with another value of Grade (2)." in table.notes


# ---- levels= the wrong way round


@pytest.mark.parametrize(
    ("levels", "call"),
    [
        ({"arm": {1: "Drug", 2: "Placebo"}}, "{'Drug': 1, 'Placebo': 2}"),
        ({"sex": {"F": "Women", "M": "Men"}}, "{'Women': 'F', 'Men': 'M'}"),
    ],
)
def test_levels_the_wrong_way_round(levels: Any, call: str) -> None:
    data = people(arm=[1, 1, 2, 2], sex=[*"FMFM"])
    with pytest.raises(ts.InputError) as error:
        ts.summary(data, "sex", by="arm", levels=levels)
    assert "your text stands first" in str(error.value)
    assert call in str(error.value)


def test_a_level_that_nobody_has_is_no_mistake() -> None:
    table = ts.summary(people(sex=[*"FF"]), "sex", levels={"sex": {"Men": "M"}})
    assert table.cell("Men") == "0"


# ---- yes or no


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
    data = people(smokes=values)
    with pytest.raises(ts.InputError, match=text):
        ts.summary(data, flags={"Smokes": {"smokes": want}})


def test_true_in_a_column_where_nobody_says_yes() -> None:
    data = people(smokes=[False, False])
    with pytest.warns(ts.SummaryWarning, match="never holds True"):
        table = ts.summary(data, flags={"Smokes": {"smokes": True}})
    assert table.cell("Smokes") == "0"


# ---- names


def test_group_names_that_are_numbers() -> None:
    data = people(arm=[1, 1, 2, 2], age=[50, 60, 70, 81])
    table = ts.summary(data, "age", by="arm").stats("mean")
    assert table.cell("age", 1) == "55.0"
    assert table.compare(1).cell("age", "2 minus 1") == table.compare("1").cell(
        "age", "2 minus 1"
    )
    assert len(table.rows_behind("age", 2)) == 2


def test_groups_with_a_space_behind_the_name() -> None:
    data = people(arm=["A", "A ", "B", " B"], age=[1, 2, 3, 4])
    assert ts.summary(data, "age", by="arm").stats("n").cell("age", "B") == "2"


@pytest.mark.parametrize(
    ("step", "text"),
    [
        (lambda t: t.cell("Mean", "A"), "Did you mean 'Mean (SD)'"),
        (lambda t: t.stats("avg"), "Did you mean 'mean'"),
        (lambda t: t.precision(avg=".1f"), "Did you mean 'mean'"),
        (lambda t: t.p_values("mann-whitney"), "Did you mean 'wilcoxon'"),
        (
            lambda t: str(t.compare("A", "hazard ratio (ci)")),
            "What fits: 'difference'",
        ),
        (
            lambda t: str(t.compare("A", "absolute difference")),
            "'absolute difference' names no comparison",
        ),
    ],
)
def test_messages_that_help(step: Any, text: str) -> None:
    data = people(arm=[*"AABB"], age=[50, 60, 70, 81])
    with pytest.raises(ts.InputError) as error:
        step(ts.summary(data, "age", by="arm"))
    assert text in str(error.value)


def test_one_group_only_is_named() -> None:
    data = people(arm=[*"AA"], age=[50, 60])
    for step in ("p_values", "compare"):
        with pytest.raises(ts.InputError, match="arm has only one, 'A'"):
            str(getattr(ts.summary(data, "age", by="arm"), step)())


def test_a_crosstab_says_how_to_test_rows_against_columns() -> None:
    data = people(sex=[*"FFMM"], ill=[*"ynyn"])
    with pytest.raises(ts.InputError, match=r'ts.summary\(data, "sex", by="ill"\)'):
        str(ts.crosstab(data, rows="sex", columns="ill").p_values())


def test_everybody_has_the_event() -> None:
    data = people(ill=[1, 1, 1], age=[50, 60, 70])
    table = ts.model(data, kind="logistic", event={"ill": 1}, predictors=["age"])
    assert (
        "Odds ratio not estimable: all of the subjects have the event." in table.notes
    )
    assert not any("separation" in note for note in table.notes)


# ---- the help


PUBLIC = [
    (f"{module.__name__}.{name}", function)
    for module in (ts, ts.plot)
    for name in module.__all__
    if isinstance(function := getattr(module, name), FunctionType)
]


@pytest.mark.parametrize(("name", "function"), PUBLIC, ids=[n for n, _ in PUBLIC])
def test_every_function_has_an_example_that_is_true(name: str, function: Any) -> None:
    help_text = doctest.DocTestFinder(recurse=False).find(function, name, globs={})
    done = [doctest.DocTestRunner().run(one) for one in help_text]
    assert sum(one.attempted for one in done) >= 2
    assert sum(one.failed for one in done) == 0
