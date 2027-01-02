"""The plan, "Known faults that become tests first", those of stage 1.

Not here: survival "at 12" (stage 2), the text for zero counts by ``.cells`` (stage 2),
file and sheet names of two pages (stage 3).
"""

from __future__ import annotations

import pytest
from table_data import (
    EVENTS,
    GRADES,
    SHIFT,
    SUBJECTS,
    cell,
    full_rows,
    n_of,
    n_percent,
    only_page,
    order,
    pilot,
    pilot_safety,
    row,
    safety,
    stops,
)

import tabsummary as ts


def test_two_different_100_percent_in_one_column_are_both_seen():
    table = (
        safety()
        .table(count_stats="n/N (%)")
        .add_count("sex")
        .add_count("race", percent_of=ts.NON_MISSING)
    )
    page = only_page(table)
    assert cell(page, "F", "Placebo") == "2/4 (50.0)"  # as written
    assert cell(page, "White", "Placebo") == "2/3 (66.7)"


def test_subjects_without_events_are_in_n():
    page = only_page(safety().table(EVENTS).add_count(rows="Any"))
    assert n_of(page)["Drug"] == 5  # S09 too
    assert cell(page, "Any", "Drug") == "4 (80.0)"
    adae, adsl = pilot("adae"), pilot("adsl")
    page = only_page(pilot_safety().table(adae).add_count(rows="Any"))
    ill = adsl[adsl["USUBJID"].isin(adae["USUBJID"])]["TRT01A"].value_counts()
    assert sum(ill) < sum(n_of(page).values()) == 254
    for arm, n in n_of(page).items():
        assert cell(page, "Any", arm) == n_percent(ill[arm], n)


def test_a_subject_with_the_same_event_twice_counts_once():
    page = only_page(safety().table(EVENTS).add_count("term"))
    assert cell(page, "Rash", "Drug") == "2 (40.0)"  # S05, and S08 twice


def test_a_subject_with_grade_1_and_grade_3_stands_in_one_column():
    ask = {"columns": ["arm", "grade"], "levels": {"grade": GRADES}}
    stops(lambda: safety().table(EVENTS, **ask).add_count("term"), "per_subject")
    table = safety().table(EVENTS, **ask, per_subject={"grade": "highest"})
    page = only_page(table.add_count("term"))
    assert row(page, "Rash")[:3] == ["0", "0", "1 (25.0)"]  # S01


def test_the_grade_columns_add_up_to_the_subjects_with_an_event():
    """The cancer data: 71 of 80 subjects had an event, 75 with the new drug."""
    adsl, adae = pilot("cancer_adsl"), pilot("cancer_adae")
    subjects = ts.subject_data(adsl, id="USUBJID", by="TRT01P")
    ask = {"columns": ["TRT01P", "AETOXGR"]}
    stops(lambda: subjects.table(adae, **ask).add_count(rows="Any"), "AETOXGR",
          "per_subject")  # fmt: skip
    table = subjects.table(adae, **ask, per_subject={"AETOXGR": "highest"})
    page = only_page(table.add_count(rows="Any", stats="n"))
    sums = {"Chemotherapy": 0, "New drug": 0}
    for column, text in zip(page.columns, row(page, "Any"), strict=True):
        sums[column[0].split("\n")[0]] += int(text)
    assert sums == {"Chemotherapy": 71, "New drug": 75}


SIZE = {1: "Low", 2: "Medium", 3: "High"}


def test_the_highest_of_a_text_is_not_that_of_the_alphabet():
    events = EVENTS.assign(size=EVENTS["grade"].map(SIZE))
    stops(
        lambda: safety()
        .table(events, per_subject={"size": "highest"})
        .add_count(rows="High", where={"size": "High"}),
        "size", "order",
    )  # fmt: skip
    table = safety().table(events, per_subject={"size": list(SIZE.values())})
    page = only_page(table.add_count(rows="High", where={"size": "High"}))
    assert row(page, "High") == ["1 (25.0)", "1 (20.0)"]  # S01 | S06


def test_low_medium_high_are_not_printed_from_a_to_z():
    size = {"III": "Low", "IV": "High"}
    data = SUBJECTS.assign(size=SUBJECTS["stage"].map(size))
    data.loc[data["id"] == "S09", "size"] = "Medium"
    said = {"id": "id", "by": "arm", "where": {"safe": "Y"}}
    levels = {"size": ["Low", "Medium", "High"]}
    page = only_page(
        ts.subject_data(data, **said).table(levels=levels).add_count("size")
    )
    assert order(page, "Low", "Medium", "High") == ["Low", "Medium", "High"]
    # the number column beside it does the same without a word
    data["sizeN"] = data["size"].map({name: i for i, name in SIZE.items()})
    page = only_page(ts.subject_data(data, **said).table().add_count("size"))
    assert order(page, "Low", "Medium", "High") == ["Low", "Medium", "High"]


def test_race_of_dm_and_of_adsl_stops():
    """``WHITE`` in one file and ``White`` in the other, for all 254 subjects."""
    adsl, dm = pilot("adsl"), pilot("dm")
    dm = dm[dm["USUBJID"].isin(adsl["USUBJID"])]
    stops(lambda: pilot_safety().table(dm).add_count("RACE"), "RACE")


@pytest.mark.parametrize("name", ["N", "statistics", "variables"])
def test_a_column_with_a_name_that_we_use_is_counted(name):
    data = SUBJECTS.rename(columns={"stage": name})
    subjects = ts.subject_data(data, id="id", by="arm", where={"safe": "Y"})
    page = only_page(subjects.table().add_count(name))
    assert cell(page, "III", "Placebo") == "4 (100)"
    assert cell(page, "IV", "Drug") == "3 (60.0)"
    assert n_of(page) == {"Placebo": 4, "Drug": 5}


@pytest.mark.parametrize("name", ["N", "statistics", "variables"])
def test_a_number_with_a_name_that_we_use_is_described(name):
    data = SUBJECTS.rename(columns={"age": name})
    subjects = ts.subject_data(data, id="id", by="arm", where={"safe": "Y"})
    page = only_page(subjects.table().add_summary(name, stats="mean"))
    assert {full_rows(page)[0][i] for i in (0, 1)} == {"69.0", "66.0"}


def test_a_condition_that_fits_nothing_stops_and_shows_the_values():
    stops(lambda: safety(where={"safe": "Y", "sex": "X"}).table().add_count("sex"),
          "sex", "'F'", "'M'")  # fmt: skip
    stops(lambda: safety().table(EVENTS).add_count("term", where={"term": "Cough"}),
          "term", "Cough")  # fmt: skip


def test_a_minimum_of_0_stays_a_minimum():
    table = safety().table(SHIFT).add_summary("worst", stats="min, max")
    assert full_rows(only_page(table)) == [["0, 2", "0, 2"]]


def test_a_value_0_stays_the_name_of_its_row():
    page = only_page(safety().table(SHIFT).add_count("base"))
    assert order(page, "0", "1") == ["0", "1"]
    assert row(page, "0") == ["3 (75.0)", "3 (60.0)"]  # S01 S02 S04 | S05 S06 S08
    assert row(page, "1") == ["1 (25.0)", "1 (20.0)"]  # S03 | S07


def test_a_subject_without_a_page_value_is_on_no_other_page():
    """``race`` of S04 is not known: the pages still hold all nine subjects."""
    table = safety().table(EVENTS, pages="race").add_count(rows="Any")
    assert sum(sum(n_of(page).values()) for page in table.pages) == 9


def test_a_page_column_that_the_subjects_do_not_have_stops():
    few = SUBJECTS.drop(columns="country")
    subjects = ts.subject_data(few, id="id", by="arm", where={"safe": "Y"})
    stops(lambda: subjects.table(EVENTS, pages="country").add_count("term"), "country")
