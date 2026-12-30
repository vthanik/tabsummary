"""The numbers of subjects in the headings: ``.show_n()``."""

from __future__ import annotations

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {"id": range(1, 7), "arm": ["A", "A", "A", "A", "B", "B"], "sex": list("FMFFMM")}
)


def people() -> ts.SubjectData:
    return ts.subject_data(PEOPLE, id="id", by="arm")


def test_they_print_by_default_and_can_be_hidden() -> None:
    table = people().summary("sex")
    assert "N = 4" in str(table)
    assert "N = " not in str(table.show_n(False))
    assert "N = 4" not in table.show_n(False).gt().as_raw_html()


def test_the_text_can_be_another() -> None:
    table = people().summary("sex").show_n("(n={n})")
    assert "(n=4)" in str(table)
    assert "(n=2)" in str(table)


def test_the_last_word_counts() -> None:
    table = people().summary("sex").show_n(False)
    assert "N = 4" in str(table.show_n())
    assert "(N=4)" in str(table.texts({"N = {n}": "(N={n})"}))
    assert "N = " not in str(table.show_n("(N={n})").show_n(False))


def test_it_is_a_habit_of_all_tables_and_a_table_can_differ() -> None:
    quiet = people().show_n(False)
    assert "N = " not in str(quiet.summary("sex"))
    assert "N = 4" in str(quiet.summary("sex").show_n())


def test_a_table_without_the_numbers_stays_as_it_is() -> None:
    table = ts.model(
        PEOPLE.assign(y=[1, 4, 2, 6, 3, 9]),
        kind="linear",
        value="y",
        predictors=["sex"],
    )
    assert "N = " not in str(table)
    assert str(table.show_n(False)) == str(table)


def test_two_tables_in_one() -> None:
    joined = ts.combine(
        {"One": people().summary("sex"), "Two": people().summary("sex")}
    )
    assert "N = " in str(joined)
    assert "N = " not in str(joined.show_n(False))
    assert "(N=4)" in str(joined.show_n("(N={n})"))
    assert "N = 4" in str(joined.show_n(False).show_n())
    own = joined.texts({"N = {n}": "all {n}", "Two": "Second"}).show_n(False)
    assert "all 4" not in str(own)
    assert "Second" in str(own)


def test_a_combined_table_can_change_what_the_study_changed() -> None:
    own = people().texts({"N = {n}": "(N={n})"})
    joined = ts.combine({"One": own.summary("sex"), "Two": own.summary("sex")})
    assert "(N=4)" in str(joined)
    assert "all 4" in str(joined.texts({"N = {n}": "all {n}"}))
    bare = str(joined.texts({"N = {n}": "", "Two": "Second"}))
    assert "(N=" not in bare
    assert "Second" in bare
    inside = ts.combine({"Both": joined, "Three": own.summary("sex")})
    assert "(N=" not in str(inside.show_n(False))
    assert "all 4" in str(inside.texts({"N = {n}": "all {n}"}))


@pytest.mark.parametrize("wrong", [{"A": 4}, 5, None, "N", "{n} of {N}"])
def test_what_is_not_a_switch_and_not_a_text_stops(wrong: object) -> None:
    with pytest.raises(ts.InputError, match=r"\.show_n\(\)"):
        people().summary("sex").show_n(wrong)  # type: ignore[arg-type]


def test_tables_with_other_subjects_can_lose_their_rows_with_n() -> None:
    few = ts.subject_data(PEOPLE, id="id", by="arm", where={"sex": "M"})
    joined = ts.combine({"All": people().summary("sex"), "Men": few.summary("sex")})
    assert " N " in str(joined)
    assert " N " not in str(joined.show_n(False))
    assert " N " not in str(ts.combine({"Both": joined}).show_n(False))
    assert str(joined.show_n(False).show_n()) == str(joined)
