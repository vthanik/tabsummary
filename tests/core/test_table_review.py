"""What an independent review of the first tables found, and lines that no test saw.

Six subjects of one treatment, three women and three men, and records made by hand.
"""

from __future__ import annotations

import time
import tracemalloc
from typing import Any

import pandas as pd
import pytest
from table_data import EVENTS, SUBJECTS, only_page, row, safety, stops

import tabsummary as ts

SIX = pd.DataFrame(
    {"id": range(1, 7), "arm": ["A"] * 6, "sex": ["F", "F", "F", "M", "M", "M"]}
)


def six(**words: Any) -> Any:
    return ts.subject_data(SIX, **{"id": "id", "by": "arm", **words})


def labels(page: Any) -> list[str]:
    return [label for label, _ in page.rows]


# ---- wrong numbers without a word


def test_a_value_n_in_the_columns_stands_beside_the_100_percent() -> None:
    shift = pd.DataFrame({
        "id": range(1, 7), "base": ["N", "N", "N", "N", "H", "H"],
        "worst": ["N", "N", "H", "H", "H", "N"],
    })  # fmt: skip
    table = six().table(shift, columns="worst", denominator_by="base").add_count("base")
    table = table.add_denominator()
    page = only_page(table)
    assert row(page, "H") == ["2", "1 (50.0)", "1 (50.0)"]
    assert row(page, "N") == ["4", "2 (50.0)", "2 (50.0)"]
    heads = [column[-1].split("\n")[0] for column in page.columns]
    assert len({*heads}) == 3  # nobody can take one N for the other
    assert "2 (50.0)" in str(table.explain("N", "N"))


def test_a_section_where_nobody_has_a_value_prints_missing() -> None:
    events = pd.DataFrame(
        {"id": [1, 2, 3, 4], "ser": ["N", "N", "Y", "Y"], "rel": ["YES", "NO", "", ""]}
    )
    page = only_page(six().table(events, row_groups="ser").add_count("rel"))
    assert row(page, "Missing") == ["2 (33.3)"]
    assert "Y" in labels(page)


def test_a_page_column_of_the_records_alone_says_that_n_stays() -> None:
    few = ts.subject_data(SIX.drop(columns="sex"), id="id", by="arm")
    events = pd.DataFrame({"id": [1, 2, 4], "term": "Rash", "sex": ["F", "F", "M"]})
    said = (
        "N is not split by sex: the subject data have no such variable, so nobody "
        "knows the value of subjects without a record."
    )
    for word in ("pages", "row_groups"):
        table = few.table(events, **{word: "sex"}).add_count("term")
        assert said in table.pages[0].notes, word
    own = six().table(events, pages="sex").add_count("term")
    assert not any("not split" in note for note in own.pages[0].notes)
    visits = pd.DataFrame({"id": [1, 1, 2], "visit": ["1", "2", "1"], "term": "Rash"})
    page = few.table(visits, pages="visit").add_count("term").pages[0]
    assert not any("not split" in note for note in page.notes)


def test_two_columns_of_per_subject_stop() -> None:
    events = pd.DataFrame({"id": [1, 1], "grade": [1, 3], "sev": ["SEVERE", "MILD"]})
    order = {"sev": ["MILD", "MODERATE", "SEVERE"], "grade": "highest"}
    stops(lambda: six().table(events, per_subject=order), "sev", "grade", "step")
    both = {"grade": "highest", "sev": "each"}
    six().table(events, per_subject=both).add_count("grade")


def test_subjects_who_are_not_at_risk_are_named_without_the_row_too() -> None:
    events = pd.DataFrame({"id": [1, 2, 4], "term": ["Rash", "Rash", "Ache"]})
    table = six().table(events).add_count("term", at_risk={"Rash": {"sex": "M"}})
    page = only_page(table)
    assert labels(page) == ["Ache"]
    said = "Rash: 2 subjects with it are not at risk (sex: M) and are not counted."
    assert said in page.notes


def test_a_listed_level_prints_beside_other_columns() -> None:
    values = pd.DataFrame({
        "id": [1, 2, 1], "test": ["Pulse", "Pulse", "Weight"], "visit": "Week 2",
        "value": [70, 80, 60],
    })  # fmt: skip
    listed = {"visit": ["Week 2", "Week 10"]}
    table = six().table(values, row_groups=["test", "visit"], levels=listed)
    page = only_page(table.add_summary("value", stats="n"))
    assert labels(page).count("Week 10") == 2
    pages = six().table(values, pages=["test", "visit"], levels=listed)
    assert [p.label for p in pages.add_summary("value", stats="n").pages] == [
        "test: Pulse, visit: Week 2", "test: Pulse, visit: Week 10",
        "test: Weight, visit: Week 2", "test: Weight, visit: Week 10",
    ]  # fmt: skip
    stage = safety().table(row_groups=["sex", "stage"], levels={"stage": ["III", "V"]})
    assert labels(only_page(stage.add_count(rows="All"))).count("V") == 2


# ---- time and memory


def many_terms(terms: int, records: int) -> Any:
    """Each record has the next term, and each class ten of them."""
    term = pd.Series(range(records)) % terms
    events = pd.DataFrame({
        "id": pd.Series(range(records)) % 6 + 1,
        "term": "T" + term.astype(str), "cls": "C" + (term // 10).astype(str),
    })  # fmt: skip
    return six().table(events).add_count("term", inside="cls", stats="n")


def test_the_time_does_not_grow_with_the_square_of_the_terms() -> None:
    start = time.perf_counter()
    assert len(only_page(many_terms(1_000, 10_000)).rows) == 1_100
    assert time.perf_counter() - start < 5  # was 14 seconds


def test_a_table_does_not_keep_all_records_for_each_row() -> None:
    table = many_terms(200, 100_000)
    tracemalloc.start()
    try:
        assert len(table.pages) == 1
        held = tracemalloc.get_traced_memory()[0]
    finally:
        tracemalloc.stop()
    assert held < 12_000_000  # one byte for each record and row would be 22 MB


# ---- messages


def test_the_advice_for_one_row_for_each_person_works() -> None:
    people = SIX.drop(columns="id")
    said = {"columns": "arm", "where": {"sex": "F"}}
    stops(lambda: ts.table(people, one_row_per_subject=True, **said),
          "subject_data", "one_row_per_subject=True")  # fmt: skip
    women = ts.subject_data(
        people, one_row_per_subject=True, by="arm", where={"sex": "F"}
    )
    assert row(only_page(women.table().add_count("sex")), "F") == ["3 (100)"]
    stops(lambda: women.table(EVENTS), "row", 'id="id"')


def test_a_fault_in_a_function_of_the_user_shows_its_own_text() -> None:
    events = pd.DataFrame({"id": [1], "term": ["Rash"]})
    table = six().table(events).add_count("term", at_least=lambda r: r.pct["A"] > 5)
    stops(lambda: table, "at_least=", "pct", "row.percent")
    ages = SIX.assign(age=50)
    wrong = ts.subject_data(ages, id="id", by="arm").table()
    wrong = wrong.add_summary("age", stats={"x": lambda values: values.nothing})
    with pytest.raises(Exception, match="nothing"):
        _ = wrong.pages


def test_a_wrong_form_of_a_word_says_what_to_write() -> None:
    study = six()
    events = pd.DataFrame({"id": [1], "term": ["Rash"], "w": [1.0], "v": [2.0]})
    stops(lambda: study.table(events, per_subject="highest"), "per_subject=", "{")
    stops(lambda: study.table(levels=["F", "M"]), "levels=", "{")
    stops(lambda: study.table(labels="Age"), "labels=", "{")
    stops(lambda: ts.subject_data(SIX, id="id", levels=["F"]), "levels=", "{")
    counted = study.table(events)
    stops(lambda: counted.add_count("term", at_risk=["Rash"]), "at_risk=", "{")
    table = counted.add_count("term")
    stops(lambda: table.precision(avg=".1f"), "precision", "avg", "mean")
    stops(lambda: table.explain("Rash", ["A"]), "explain", "column header")
    same = study.table(
        events,
        columns="arm",
        variables_in_columns=True,
        labels={"w": "Size", "v": "Size"},
    )
    stops(lambda: same.add_summary("w", "v", stats="n"), "Size", "labels=")


def test_a_page_column_with_a_space_in_the_title() -> None:
    people = SIX.rename(columns={"sex": "s x"})
    table = ts.subject_data(people, id="id", by="arm").table(pages="s x")
    table = table.add_count(rows="All").title("By {s x}")
    assert repr(table).split("\n")[0].strip() == "By F"


# ---- smaller points


def test_the_numbers_say_the_class_of_a_term() -> None:
    events = pd.DataFrame(
        {"id": [1, 2, 3], "cls": ["Skin", "Skin", "Eye"], "term": "Pain"}
    )
    numbers = six().table(events).add_count("term", inside="cls", stats="n").numbers
    pain = numbers[(numbers["level"] == "Pain") & (numbers["statistic"] == "n")]
    assert dict(zip(pain["within"], pain["value"], strict=True)) == {
        "cls = Skin": 2, "cls = Eye": 1,
    }  # fmt: skip


def test_a_cumulative_count_needs_its_cumulative_percent() -> None:
    table = six().table()
    stops(lambda: table.add_count("sex", stats="cumulative n (%)"),
          r"cumulative n \(cumulative %\)")  # fmt: skip


def test_a_heading_that_stands_below_two_treatments_is_not_clear() -> None:
    table = safety().table(EVENTS, columns=["arm", "sex"])
    counted = table.add_count("term", sort_by="M")
    stops(lambda: counted, "sort_by=", "Placebo | M", "Drug | M")
    events = pd.DataFrame({"id": [1, 4, 5], "term": ["Ache", "Rash", "Rash"]})
    one = six().table(events, columns=["arm", "sex"]).add_count("term", sort_by="M")
    assert labels(only_page(one)) == ["Rash", "Ache"]


def test_the_note_names_the_section_of_the_100_percent() -> None:
    table = safety().table(EVENTS, row_groups="sex", denominator_by="arm")
    page = only_page(table.add_count(rows="Any"))
    said = "Percentages: 100 % is the subjects with the same sex and arm."
    assert said in page.notes


# ---- lines that no test saw


def test_the_lowest_grade_of_each_subject() -> None:
    table = safety().table(EVENTS, per_subject={"grade": "lowest"})
    page = only_page(table.add_count("grade"))
    # S01 S02 S03 | S05 S08, then S04 | S07, then nobody | S06
    assert row(page, "1") == ["3 (75.0)", "2 (40.0)"]
    assert row(page, "2") == ["1 (25.0)", "1 (20.0)"]
    assert row(page, "3") == ["0", "1 (20.0)"]


def test_only_single_treatments_decide_at_least() -> None:
    """Rash: 1 and 2 subjects, together 3."""
    total = safety().table(EVENTS, total=True).add_count("term", at_least=3)
    assert labels(only_page(total)) == ["Headache"]
    arms = {"Placebo": "Placebo", "Drug": "Drug", "Any": ["Placebo", "Drug"]}
    joined = safety(levels={"arm": arms}).table(EVENTS).add_count("term", at_least=3)
    assert labels(only_page(joined)) == ["Headache"]
    exact = safety().table(EVENTS).add_count("term", at_least=2)
    assert {*labels(only_page(exact))} == {"Rash", "Itching", "Headache"}


def test_events_of_subjects_who_are_not_at_risk_do_not_count() -> None:
    table = safety().table(EVENTS).add_count(
        "term", at_risk={"Rash": {"sex": "F"}}, stats=["n", "events"]
    )  # fmt: skip
    rows = only_page(table).rows
    at = [label for label, _ in rows].index("Rash")
    assert [cells for _, cells in rows[at + 1 : at + 3]] == [["1", "1"], ["2", "1"]]


def test_the_treatment_of_the_page_as_100_percent() -> None:
    table = safety().table(EVENTS, pages="arm", columns="sex", denominator_by="arm")
    first = table.add_count("term", stats="n/N (%)").pages[0]
    assert row(first, "Itching") == ["1/4 (25.0)", "1/4 (25.0)"]  # S02 | S03


def test_missing_stands_last_also_if_it_is_the_most_frequent() -> None:
    events = pd.DataFrame({"id": [1, 2, 3], "rel": ["YES", "", ""]})
    page = only_page(six().table(events).add_count("rel", sort="frequency"))
    assert labels(page) == ["YES", "Missing"]


def test_a_missing_value_of_the_subjects_has_a_row_on_each_page() -> None:
    pages = safety().table(pages="sex").add_count("race").pages
    assert [row(page, "Missing") for page in pages] == [["0", "0"], ["1 (50.0)", "0"]]


def test_the_n_of_a_section_is_that_of_the_page() -> None:
    pages = safety().table(pages="sex", row_groups="stage").add_count(rows="All").pages
    assert [row(page, "IV")[:2] for page in pages] == [
        ["(N=0)", "(N=2)"], ["(N=0)", "(N=1)"],
    ]  # fmt: skip


def test_missing_counts_subjects_of_the_page() -> None:
    values = pd.DataFrame({"id": [1, 1, 2], "value": [5.0, None, None]})
    page = only_page(six().table(values).add_summary("value", stats=["n", "missing"]))
    assert [cells for _, cells in page.rows][-2:] == [["1"], ["1"]]
    men = safety().table(pages="sex").add_summary("weight", stats="missing (missing %)")
    assert men.pages[1].rows[0][1] == ["0", "1 (50.0)"]  # S09 of S08 S09


def test_the_notes_count_only_the_subjects_of_the_table() -> None:
    more = pd.concat([EVENTS, pd.DataFrame([{**EVENTS.iloc[-1], "related": ""}])])
    said = safety().table(more).add_count("term", where={"related": "!=NOT RELATED"})
    note = "related: 1 record with a missing value is counted."
    assert note in only_page(said).notes  # S03, not S10
    listed = safety().table(more, levels={"term": ["Rash"]}).add_count("term")
    notes = " ".join(only_page(listed).notes)
    assert "Not shown: 7 subjects with another value of term" in notes  # all but S08


def test_the_total_holds_only_the_treatments_that_print() -> None:
    study = safety(levels={"arm": ["Drug"]})
    page = only_page(study.table(EVENTS, total=True).add_count("term"))
    assert row(page, "Rash") == ["2 (40.0)", "2 (40.0)"]


def test_the_numbers_name_their_page() -> None:
    numbers = safety().table(pages="sex").add_count(rows="All").numbers
    assert {*numbers["page"]} == {"sex: F", "sex: M"}
    assert len(SUBJECTS) == 10


def test_a_note_says_which_rows_a_limit_leaves_out() -> None:
    events = pd.DataFrame(
        {"id": [1, 2, 3, 4], "class": "Skin", "term": ["Rash", "Rash", "Rash", "Itch"]}
    )
    table = six(labels={"term": "Preferred term"}).table(events)
    both = only_page(table.add_count("term", inside="class", at_least="20%"))
    note = "Preferred term: rows with at least 20% in any group are shown."
    assert note in both.notes
    one = only_page(table.add_count("term", at_least=2))
    assert "Rows with at least 2 subjects in any group are shown." in one.notes
    own = only_page(table.add_count("term", at_least=lambda r: r.n["A"] > 1))
    assert "Only some of the rows are shown." in own.notes
    alone = ts.subject_data(SIX, id="id").table(events).add_count("term", at_least=2)
    assert "Rows with at least 2 subjects are shown." in only_page(alone).notes
    every = only_page(table.add_count("term"))
    assert not any("shown" in note for note in every.notes)


@pytest.mark.parametrize(
    ("label", "said", "wanted"),
    [
        ("Highest grade", "highest", "highest"),
        ("Worst grade", "highest", "highest"),
        ("Grade", "lowest", "lowest"),
        ("Grade", [1, 2, 3], "highest"),
    ],
)
def test_a_note_says_that_one_grade_of_a_subject_counts(label, said, wanted) -> None:
    events = pd.DataFrame({"id": [1, 1, 2], "term": "Rash", "grade": [1, 3, 2]})
    study = six(labels={"grade": label})
    table = study.table(events, columns="grade", per_subject={"grade": said})
    note = f"Each subject is counted at the {wanted} level."
    assert note in only_page(table.add_count("term")).notes
    each = study.table(events, per_subject={"grade": "each"}).add_count("grade")
    assert not any("counted at" in text for text in only_page(each).notes)


def test_a_note_on_missing_values_names_the_step_that_counts_them() -> None:
    """The step beside it also asks for this column, and counts none of them."""
    more = pd.concat([EVENTS, pd.DataFrame([{**EVENTS.iloc[-1], "related": ""}])])
    table = safety().table(more).add_count(
        "term", where={"related": "!=NOT RELATED"}, label="Maybe related"
    )
    said = str(table.add_count("term", where={"related": "RELATED"}, label="Related"))
    note = "Maybe related, related: 1 record with a missing value is counted."
    assert note in " ".join(said.split())
