"""``tests="chi-square or fisher"``: Fisher where an expected count is below 5.

Two groups of 20 subjects. With a and b subjects in a row, the expected counts of the
subjects with the event are both (a + b) / 2. The p-values are those of R 4.5,
``chisq.test(correct = FALSE)`` and ``fisher.test``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import only_page, row, stops

import tabsummary as ts

IDS = [f"{arm}{i:02}" for arm in "AB" for i in range(20)]
PEOPLE = pd.DataFrame({"id": IDS, "arm": [name[0] for name in IDS],
                       "age": [*range(40, 80)]})  # fmt: skip
COUNTS = {"Cough": (3, 9), "Rash": (1, 6), "Edge": (1, 9)}
P = {"Cough": "0.038", "Rash": "0.091", "Edge": "0.003"}
"""chi-square 0.0384, Fisher 0.0915 (chi-square 0.037), chi-square 0.0035 (Fisher
0.0084): 10 / 2 is 5, and that is not below 5."""
EITHER = "chi-square or fisher"


def events(counts: Any = None) -> pd.DataFrame:
    return pd.DataFrame([
        {"id": f"{arm}{i:02}", "term": term}
        for term, both in (counts or COUNTS).items()
        for arm, count in zip("AB", both, strict=True) for i in range(count)
    ])  # fmt: skip


def table(counts: Any = None, **words: Any) -> Any:
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    return people.table(events(counts), **words).add_count("term")


def p_note(made: Any) -> str:
    (found,) = [n for n in only_page(made).notes if n.startswith("p-value")]
    return found


@pytest.mark.parametrize("to", [None, "A"])
def test_each_row_gets_its_test(to: str | None) -> None:
    made = table().add_comparison("p-value", tests=EITHER, reference=to)
    for term, p in P.items():
        assert row(only_page(made), term)[-1] == p, term


def test_the_note_names_the_rows() -> None:
    made = table().add_comparison("p-value", tests=EITHER)
    assert p_note(made) == (
        "p-value: Fisher exact test for Rash, because an expected count is below 5; "
        "chi-square test for the other percentages."
    )
    counts = {"Cough": (3, 9), "Rash": (1, 6), "Ache": (0, 2), "Pain": (2, 4)}
    made = table(counts).add_comparison("p-value", tests=EITHER)
    assert p_note(made) == (
        "p-value: chi-square test for Cough; Fisher exact test for the other "
        "percentages, because an expected count is below 5."
    )


def test_all_rows_with_the_same_test() -> None:
    made = table({"Cough": (3, 9)}).add_comparison("p-value", tests=EITHER)
    assert p_note(made) == (
        "p-value: chi-square test, because no expected count is below 5."
    )
    made = table({"Rash": (1, 6)}).add_comparison("p-value", tests=EITHER)
    assert p_note(made) == (
        "p-value: Fisher exact test, because an expected count is below 5."
    )


def test_many_rows_are_counted() -> None:
    counts = {f"few {i}": (1, 6) for i in range(12)}
    counts |= {f"more {i}": (3, 9) for i in range(13)}
    made = table(counts).add_comparison("p-value", tests=EITHER)
    assert p_note(made) == (
        "p-value: Fisher exact test where an expected count is below 5 (12 of 25); "
        "chi-square test for the other percentages."
    )


def test_beside_the_test_of_numbers() -> None:
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    made = people.table(events()).add_summary("age", stats="mean").add_count("term")
    made = made.add_comparison("p-value", tests=EITHER)
    notes = only_page(made).notes
    assert "p-value: Welch t test for age." in notes
    assert (
        "p-value: Fisher exact test for Rash, because an expected count is below 5; "
        "chi-square test for the other percentages." in notes
    )


def test_one_column_of_several() -> None:
    sex = PEOPLE.assign(sex=["F", "M"] * 20)
    made = ts.subject_data(sex, id="id", by="arm").table(events()).add_count("sex")
    made = made.add_count("term").add_comparison(
        "p-value", tests={"sex": "fisher", "term": EITHER}
    )
    notes = only_page(made).notes
    assert "p-value: Fisher exact test for sex." in notes
    assert (
        "p-value: Fisher exact test for Rash, because an expected count is below 5; "
        "chi-square test for the other rows of term." in notes
    )


def test_a_whole_column_has_one_test() -> None:
    """R: fisher.test(rbind(c(5, 10, 5), c(9, 9, 2))) is 0.3425, expected 3.5."""
    answers = [*"x" * 5, *"y" * 10, *"z" * 5, *"x" * 9, *"y" * 9, *"z" * 2]
    people = PEOPLE.assign(answer=answers)
    made = ts.subject_data(people, id="id", by="arm").table().add_count("answer")
    page = only_page(made.add_comparison("p-value", tests=EITHER))
    assert row(page, "answer")[-1] == "0.342"


def test_a_row_with_two_tests_names_the_pair() -> None:
    """C has 20 subjects too: 1 and 6 is Fisher, 1 and 9 is chi-square."""
    third = PEOPLE[PEOPLE["arm"] == "B"].assign(arm="C")
    third["id"] = third["id"].str.replace("B", "C")
    more = pd.DataFrame({"id": [f"C{i:02}" for i in range(9)], "term": "Rash"})
    people = pd.concat([PEOPLE, third], ignore_index=True)
    data = pd.concat([events({"Rash": (1, 6), "Cough": (9, 9)}), more])
    made = ts.subject_data(people, id="id", by="arm").table(data).add_count("term")
    made = made.add_comparison("p-value", tests=EITHER, reference="A")
    assert p_note(made) == (
        "p-value: Fisher exact test for Cough (C with A) and Rash (B with A), because "
        "an expected count is below 5; chi-square test for the other percentages."
    )
    assert row(only_page(made), "Rash")[-2:] == ["0.091", "0.003"]


def test_sections_are_named() -> None:
    data = pd.concat([events({"Rash": (1, 6)}).assign(visit=1),
                      events({"Rash": (3, 9)}).assign(visit=2)])  # fmt: skip
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    made = people.table(data, row_groups="visit").add_count("term")
    made = made.add_comparison("p-value", tests=EITHER)
    assert "Fisher exact test for Rash (visit: 1)" in p_note(made)


def test_numbers_say_the_method_of_each_row() -> None:
    found = table().add_comparison("p-value", tests=EITHER).numbers
    found = found[found["statistic"] == "p"].set_index("level")["method"]
    assert found["Rash"] == "Fisher exact test"
    assert "hi-square" in found["Cough"]


def test_both_orders_of_the_words() -> None:
    one, other = (
        table().add_comparison("p-value", tests=text)
        for text in (EITHER, "Fisher or chi-square")
    )
    assert str(one) == str(other)


def test_strata_stop() -> None:
    people = PEOPLE.assign(site=["x", "y"] * 20)
    made = ts.subject_data(people, id="id", by="arm").table(events()).add_count("term")
    stops(
        lambda: made.add_comparison("p-value", tests=EITHER, strata="site"),
        "strata=", 'tests="chi-square"', '"fisher"',
    )  # fmt: skip


def test_subgroups_are_named() -> None:
    """All subjects: 3 and 9 of 20. In each half: at most 2 and 5 of 10, below 5."""
    data = PEOPLE.assign(sex=["F", "M"] * 20)
    people = ts.subject_data(data, id="id", by="arm")
    made = people.table(events({"Cough": (3, 9)}), subgroups="sex").add_count("term")
    assert p_note(made.add_comparison("p-value", tests=EITHER)) == (
        "p-value: chi-square test for Cough (all subjects); Fisher exact test for the "
        "other percentages, because an expected count is below 5."
    )


def test_a_subgroup_names_the_pair_only_if_it_has_both_tests() -> None:
    """5 and 5 of 20: expected is 5. 5 and 0: 2.5. Each subgroup has at most 3 and 3."""
    third = PEOPLE[PEOPLE["arm"] == "B"].assign(arm="C")
    third["id"] = third["id"].str.replace("B", "C")
    people = pd.concat([PEOPLE, third], ignore_index=True)
    people = people.assign(sex=["F", "M"] * 30)
    for rash, place in ((5, "all subjects"), (0, "all subjects, B with A")):
        more = pd.DataFrame({"id": [f"C{i:02}" for i in range(rash)], "term": "Rash"})
        data = pd.concat([events({"Rash": (5, 5)}), more])
        study = ts.subject_data(people, id="id", by="arm")
        made = study.table(data, subgroups="sex").add_count("term")
        made = made.add_comparison("p-value", tests=EITHER, reference="A")
        assert f"chi-square test for Rash ({place});" in p_note(made)


def test_one_column_with_one_test_names_the_column() -> None:
    """R: fisher.test(rbind(c(5, 10, 5), c(9, 9, 2))), expected count 3.5."""
    people = PEOPLE.assign(
        answer=[*"x" * 5, *"y" * 10, *"z" * 5, *"x" * 9, *"y" * 9, *"z" * 2],
        sex=["F", "M"] * 20,
    )
    made = ts.subject_data(people, id="id", by="arm").table()
    made = made.add_count("answer", "sex").add_summary("age", stats="mean")
    small = made.add_comparison("p-value", tests={"answer": EITHER})
    assert (
        "p-value: Fisher exact test for answer, because an expected count is below 5."
        in only_page(small).notes
    )
    large = made.add_comparison("p-value", tests={"sex": EITHER, "answer": "fisher"})
    assert (
        "p-value: chi-square test for sex, because no expected count is below 5."
        in only_page(large).notes
    )
