"""``.explain()``: who is counted in a cell, what 100 % is, and the rows behind it."""

from __future__ import annotations

from table_data import EVENTS, VISITS, safety, stops


def test_a_count_says_who_is_counted_and_what_100_percent_is() -> None:
    table = safety().table(EVENTS, where={"teae": "Y"}).add_count("term")
    found = table.explain("Rash", "Drug")
    lines = found.text.split("\n")
    assert lines[0] == "Rash | Drug: 2 (40.0)"
    assert lines[1] == (
        "Counts 2 subjects with 3 records: arm: Drug; teae: Y; term: Rash."
    )
    assert lines[2].startswith("100 % is 5 subjects: ")
    assert "Subject data: 10 rows, 9 with safe: Y." in lines
    assert any(line.startswith("Left out: 1 record of") for line in lines)
    assert "n = 2" in lines
    assert "percent = 40" in lines
    assert [*found.records["id"]] == ["S05", "S08", "S08"]
    assert str(found) == found.text


def test_a_mean_gives_the_values_and_who_has_none() -> None:
    table = safety().table().add_summary("weight", stats="mean")
    found = table.explain("weight", "Drug")
    assert "Uses 4 values of weight: arm: Drug." in found.text
    assert "1 subject without a value. N is 5." in found.text
    assert "mean = 69.15" in found.text  # (90.1 + 55 + 61.3 + 70.2) / 4
    assert [*found.records["id"]] == ["S05", "S06", "S07", "S08"]


def test_the_page_and_the_section_stand_in_front_of_the_row() -> None:
    table = safety().table(EVENTS, pages="sex", row_groups="class").add_count("term")
    stops(lambda: table.explain("Rash", "Drug"), "2 rows", "sex: F > Allergy > Rash")
    found = table.explain("sex: M > Allergy > Rash", "Drug")
    assert found.text.startswith("sex: M > Allergy > Rash | Drug: 1 (50.0)\n")
    assert "sex: M; class: Allergy; arm: Drug; term: Rash." in found.text


def test_a_wrong_row_or_column_names_the_right_ones() -> None:
    table = safety().table(EVENTS).add_count("term")
    stops(lambda: table.explain("Rahs", "Drug"), "no row 'Rahs'", "Rash")
    stops(lambda: table.explain("Rash", "Drugs"), "no column 'Drugs'", "Drug")
    stops(lambda: table.explain("Rash"), r'\.explain\("Rash", "Placebo"\)')


def test_a_column_below_another_one_has_both_names() -> None:
    table = safety().table(
        EVENTS, columns=["arm", "grade"], per_subject={"grade": "highest"}
    )
    found = table.add_count("term").explain("Rash", "Placebo > 3")
    assert "Counts 1 subject with 1 record: arm: Placebo; grade: 3; term" in found.text
    assert "one value of grade, see per_subject=" in found.text
    assert [*found.records["grade"]] == [3]


def test_a_cumulative_count_says_how_many_rows_it_adds() -> None:
    table = safety().table().add_count("race", stats="cumulative n")
    assert table.explain("Asian", "Drug").text.endswith("\ncumulative n = 2")
    assert "Cumulative" not in table.explain("Asian", "Drug").text  # the first row
    found = table.explain("White", "Drug").text
    assert "Cumulative: this row and 1 above it.\n" in found
    assert found.endswith("\ncumulative n = 5")


def test_subjects_without_a_record_are_not_told_as_missing_values() -> None:
    """S04 and S09 did not come at week 10."""
    table = safety().table(VISITS, where={"param": "Weight", "visit": "Week 10"})
    found = table.add_summary("value", stats="mean").explain("value", "Placebo")
    assert "1 subject without a record. N is 4." in found.text
    assert "without a value" not in found.text
