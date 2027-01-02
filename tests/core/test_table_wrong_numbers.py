"""Numbers that an independent check found wrong, without a word from the program.

Highest severity of each subject: S01 severe, S02 and S03 mild, S04 moderate, S05
moderate, S06 severe, S07 moderate, S08 mild. S09 has no event.
"""

from __future__ import annotations

from functools import partial

import pandas as pd
from table_data import EVENTS, SUBJECTS, only_page, row, rows, safety, share_of, stops

import tabsummary as ts

ORDER = {"sev": ["MILD", "MODERATE", "SEVERE"]}


def test_a_capital_n_in_front_of_the_percent_stops() -> None:
    table = safety().table(EVENTS)
    stops(lambda: table.add_count("term", stats="N"), "column header", 'write "n"')
    for wrong in ("N (%)", "N (%) (ci)"):
        step = partial(table.add_count, "term", stats=wrong)
        stops(step, "column header", r"n \(%\)")
    page = only_page(table.add_count(rows="Any", stats="n/N (%)"))
    assert row(page, "Any") == ["4/4 (100)", "4/5 (80.0)"]


def test_with_the_highest_grade_in_columns_nobody_is_above_100_percent() -> None:
    for of in ("with_record", "with_value"):
        table = safety().table(
            EVENTS, columns=["arm", "sev"], per_subject=ORDER, **share_of(of)
        )
        page = only_page(table.add_count("class", stats="n/N (%)"))
        assert row(page, "Allergy") == [
            "2/4 (50.0)", "0/4", "1/4 (25.0)", "1/4 (25.0)", "1/4 (25.0)", "0/4",
        ]  # fmt: skip
        assert row(page, "Nervous system") == [
            "1/4 (25.0)", "2/4 (50.0)", "0/4", "1/4 (25.0)", "1/4 (25.0)", "1/4 (25.0)",
        ]  # fmt: skip


def test_the_column_of_the_highest_grade_is_no_100_percent() -> None:
    table = safety().table(EVENTS, columns=["arm", "sev"], per_subject=ORDER)
    stops(
        lambda: table.add_count("class", denominator_by="sev"),
        "each row",
        '"with_record"',
    )


def test_a_class_below_the_highest_severity_is_never_larger_than_it() -> None:
    table = safety().table(EVENTS, per_subject=ORDER)
    page = only_page(table.add_count("class", inside="sev", stats="n"))
    assert [(label, cells) for label, cells in page.rows] == [
        ("MILD", ["2", "1"]), ("Allergy", ["2", "1"]), ("Nervous system", ["1", "0"]),
        ("MODERATE", ["1", "2"]), ("Allergy", ["0", "1"]),
        ("Nervous system", ["1", "1"]),
        ("SEVERE", ["1", "1"]), ("Allergy", ["1", "0"]), ("Nervous system", ["0", "1"]),
    ]  # fmt: skip


def test_a_column_of_the_subjects_beside_records_says_who_is_counted() -> None:
    table = safety().table(EVENTS)
    page = only_page(table.add_summary("age", stats="n").add_count("sex", stats="n"))
    assert row(page, "age") == ["4", "4"]  # S09 has no event
    said = "age and sex: only the subjects with a record are counted, 8 of 9."
    assert any(said in note for note in page.notes), page.notes
    # all subjects have a record: nothing to say
    page = only_page(safety().table().add_summary("age", stats="n"))
    assert not any("with a record" in note for note in page.notes)


def test_a_row_name_in_at_risk_that_fits_nothing_stops() -> None:
    table, risk = safety().table(EVENTS), {"Rahs": {"sex": "F"}}
    wrong = "'Rahs'. Did you mean 'Rash'"
    stops(lambda: table.add_count("term", at_risk=risk), "at_risk=", wrong)


def test_the_limit_and_the_order_use_the_subjects_at_risk() -> None:
    risk = {"Headache": {"sex": "F"}}
    # Headache: S01 F, S03 M; S05, S06, S07 F. Women: S01, S02 and S05, S06, S07.
    # Without the man: 1 of 2 and 3 of 3. Rash: S01; S05, S08.
    table = safety().table(EVENTS)
    page = only_page(
        table.add_count("term", at_risk=risk, stats="n/N (%)", sort_by="Placebo")
    )
    assert row(page, "Headache") == ["1/2 (50.0)", "3/3 (100)"]
    assert [label for label, _ in page.rows] == [
        "Itching", "Dizziness", "Headache", "Rash",
    ]  # fmt: skip
    men = {"Headache": {"sex": "M"}}
    page = only_page(table.add_count("term", at_risk=men, at_least=2))
    assert "Headache" not in [label for label, _ in page.rows]


def test_a_section_of_the_subjects_as_100_percent_stays_in_its_treatment() -> None:
    table = safety().table(EVENTS, row_groups="sex", denominator_by="sex")
    page = only_page(table.add_count(rows="Any", stats="n/N (%)"))
    # Women: 2 on Placebo, 3 on Drug, all with an event. Men: 2 of 2, 1 of 2.
    assert rows(page, "Any") == [
        ["2/2 (100)", "3/3 (100)"],
        ["2/2 (100)", "1/2 (50.0)"],
    ]


def test_two_different_100_percent_show_both_numbers() -> None:
    table = (
        safety()
        .table(EVENTS, denominator="with_value", count_stats="n/N (%)")
        .add_count(rows="Any")
    )
    page = only_page(table.add_count("related"))
    assert row(page, "Any") == ["4/4 (100)", "4/5 (80.0)"]


def test_grades_and_visits_get_different_advice() -> None:
    table = safety().table(EVENTS, columns=["arm", "grade"]).add_count("term")
    stops(lambda: table, '"highest"', "visit", '"each"')


def test_inputs_that_crashed_have_a_message() -> None:
    table = safety().table(EVENTS, denominator_by="sex")
    stops(lambda: table.add_count(rows="Any"), "denominator_by=", "does not split")
    people = SUBJECTS.assign(flag=True, text=SUBJECTS["age"].map(str))
    table = ts.table(people, id="id")
    stops(lambda: table.add_summary("flag"), "must be numeric", "add_count")
    stops(lambda: table.add_summary("text"), "numbers as text")


def test_messages_name_the_right_word() -> None:
    stops(
        lambda: ts.table(SUBJECTS, id="id", where={"sex": "F"}),
        r"ts\.subject_data\(data, id='id', where=\{'sex': 'F'\}\)\.table\(\)",
    )
    table = safety().table(EVENTS, pages="term")
    other = pd.DataFrame({"id": ["S01"], "dose": [5]})
    stops(lambda: table.add_count("dose", data=other), "pages=", "no variable")
    stops(lambda: safety().table().title("Events, {sex}"), "pages=")
    stops(lambda: safety().table(EVENTS, where={"grade": (1, 3)}), ">=1, <=3")
    lowest = {"sev": "lowest"}
    stops(lambda: safety().table(EVENTS, per_subject=lowest), "which value is the low")


def test_a_mean_over_both_periods_of_a_crossover_names_the_total() -> None:
    people = pd.DataFrame(
        {"id": ["1", "1", "2", "2"], "arm": ["A", "B"] * 2, "auc": [1.0, 2.0, 3.0, 4.0]}
    )
    study = ts.subject_data(people, id="id", by="arm", crossover=True)
    table = study.table(total="All").add_summary("auc", stats="mean")
    stops(lambda: table, "'All'", "both treatments", "total=")


def test_a_label_that_is_the_statistic_does_not_repeat() -> None:
    table = safety().table(EVENTS).add_count(rows="Any").add_count(
        rows="Events", stats="events"
    )  # fmt: skip
    assert [label for label, _ in only_page(table).rows] == ["Any, n (%)", "Events"]


def test_a_section_without_rows_has_no_heading() -> None:
    data = pd.DataFrame(
        {
            "id": ["S01", "S01", "S05", "S05"],
            "visit": ["Baseline", "Week 4"] * 2,
            "change": [None, 1.0, None, 2.0],
        }
    )
    page = only_page(
        safety()
        .table(data, row_groups="visit")
        .add_summary("change", stats=["n", "mean"])
    )
    assert "Baseline" not in [label for label, _ in page.rows]


def test_no_note_on_missing_records_if_all_subjects_are_the_100_percent() -> None:
    people = pd.DataFrame({"ID": range(6), "ARM": ["A"] * 3 + ["B"] * 3})
    changes = pd.DataFrame({"ID": [0, 1, 3], "CHANGE": ["Low", "High", "Low"]})
    table = ts.subject_data(people, id="ID", by="ARM").table(
        changes, columns="CHANGE", denominator_by="ARM"
    )
    assert "with a record" not in str(table.add_count("ARM"))
