"""``.add_numbers()``: numbers that somebody else calculated, and ``ts.table()`` alone.

The means of these frames are invented. The table must print them as they are.
"""

from __future__ import annotations

import inspect
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import (
    EVENTS,
    SUBJECTS,
    content,
    everything,
    heading,
    labels,
    n_of,
    only_page,
    row,
    safety,
    stops,
)

import tabsummary as ts

OWN = pd.DataFrame(
    [
        ("Cmax", "Placebo", 9.64, 2.1),
        ("Cmax", "Drug", 11, 3),
        ("AUC", "Drug", 4.25, None),
        ("AUC", "Placebo", None, None),
    ],
    columns=["label", "arm", "mean", "sd"],
)
CELL = "{mean:.1f} ({sd:.2f})"
WAY = {"rows": "label", "columns": "arm", "stats": CELL}
ALONE = "All numbers were calculated outside this table."


def add(table: Any = None, frame: Any = OWN, **words: Any) -> Any:
    table = safety().table() if table is None else table
    return table.add_numbers(frame, **{**WAY, **words})


def blocks(page: Any, label: str) -> list[list[str]]:
    return [cells for text, cells in page.rows if text.strip() == label]


# ---- the words of the plan


def test_words() -> None:
    names = [*inspect.signature(ts.Table.add_numbers).parameters]
    assert names == ["self", "data", "rows", "columns", "stats", "row_groups", "label"]
    assert [*inspect.signature(ts.table).parameters][:2] == ["data", "id"]


def test_beside_rows_that_are_calculated_here() -> None:
    page = only_page(add(safety().table().add_summary("age", stats="mean")))
    assert labels(page) == ["age", "Cmax", "AUC"]  # the order of the frame
    assert row(page, "Cmax") == ["9.6 (2.10)", "11.0 (3.00)"]
    assert row(page, "age") == ["69.0", "66.0"]
    assert n_of(page) == {"Placebo": 4, "Drug": 5}
    assert "Calculated outside this table: Cmax, AUC." in page.notes


def test_nothing_is_calculated() -> None:
    """The cells hold what the frame says, also if it cannot be true."""
    wrong = pd.DataFrame({"label": "n (%)", "arm": ["Placebo", "Drug"],
                          "n": [900, 0], "pct": [250.0, 0.0]})  # fmt: skip
    page = only_page(add(frame=wrong, stats="{n} ({pct:.1f})"))
    assert row(page, "n (%)") == ["900 (250.0)", "0 (0.0)"]


def test_the_numbers_are_marked_as_brought_in() -> None:
    made = add(safety().table().add_summary("age", stats="mean"))
    data = made.numbers
    own = data[data["kind"] == "number"]
    assert {*own["method"]} == {"brought in"}
    assert "brought in" not in {*data[data["kind"] != "number"]["method"]}
    assert {*own["level"]} == {"Cmax", "AUC"}
    one = own[(own["level"] == "Cmax") & (own["group"] == "Drug")]
    assert [*zip(one["statistic"], one["value"], one["text"], strict=True)] == [
        ("mean", 11, "11.0"),
        ("sd", 3, "3.00"),
    ]
    assert one["count"].isna().all()
    assert one["denominator"].isna().all()


def test_many_rows_are_not_all_named_in_the_note() -> None:
    frame = pd.DataFrame({"label": [*"ABCDEFG"], "arm": "Drug", "mean": 1})
    made = safety().table().add_summary("age", stats="mean")
    page = only_page(add(made, frame, stats="{mean}"))
    assert "Calculated outside this table: A, B, C, D, E, and 2 more rows." in (
        page.notes
    )


# ---- the cells


def test_a_list_and_a_dictionary_of_statistics() -> None:
    page = only_page(add(stats=["{mean:.1f}", "{sd:.2f}"]))
    assert labels(page) == ["Cmax", "Mean", "SD", "AUC", "Mean", "SD"]
    assert blocks(page, "SD") == [["2.10", "3.00"], ["NE", "NE"]]
    page = only_page(add(stats={"Average": "{mean:.1f}", "Spread": "{sd:.2f}"}))
    assert labels(page) == ["Cmax", "Average", "Spread", "AUC", "Average", "Spread"]
    page = only_page(add(safety().table(columns="arm", stats_in_columns=True),
                         stats=["{mean:.1f}", "{sd:.2f}"]))  # fmt: skip
    assert row(page, "Cmax") == ["9.6", "2.10", "11.0", "3.00"]


def test_a_number_without_a_value_and_a_cell_without_a_row() -> None:
    page = only_page(add())
    assert row(page, "AUC") == ["NE", "4.3 (NE)"]
    assert "Abbreviation: NE, not estimable." in page.notes
    page = only_page(add(frame=OWN[:3]))
    assert row(page, "AUC") == ["", "4.3 (NE)"]


def test_decimals() -> None:
    page = only_page(add(stats="mean"))
    assert row(page, "Cmax") == ["9.64", "11.00"]  # as many as the column has
    page = only_page(add(stats="mean").precision(mean=".1f"))
    assert row(page, "Cmax") == ["9.6", "11.0"]
    page = only_page(add(stats="{mean:.3f}").precision(mean=".1f"))
    assert row(page, "Cmax") == ["9.640", "11.000"]
    page = only_page(add(stats="mean").precision(".1f", rows="Cmax"))
    assert row(page, "Cmax") == ["9.6", "11.0"]
    assert row(page, "AUC") == ["NE", "4.25"]


def test_other_values() -> None:
    frame = OWN.assign(mean=[float("inf"), -1.25, -0.04, 1234.5], text="<0.1")
    page = only_page(add(frame=frame, stats="{mean:.1f}"))
    assert row(page, "Cmax") == ["∞", "-1.3"]
    assert row(page, "AUC") == ["1234.5", "0.0"]
    assert row(only_page(add(frame=frame, stats="text")), "AUC") == ["<0.1", "<0.1"]


def test_p_values() -> None:
    frame = OWN.assign(p_value=[0.0004, 0.05, 0.9999, 0.5])
    page = only_page(add(frame=frame, stats="{p_value}"))
    assert row(page, "Cmax") == ["<0.001", "0.050"]
    assert row(page, "AUC") == ["0.500", ">0.999"]


@pytest.mark.parametrize(
    ("stats", "said"),
    [
        (None, r'stats="\{mean\}"'),
        ("mean of", "names no variable.*in braces"),
        ("{men}", "no variable 'men'.*'mean'"),
        ("{mean:one}", "not a number of decimals"),
        ("{mean", "brace has no partner"),
        ("", "write a text"),
        ([], "stats= is empty"),
        (len, "a function calculates"),
    ],
)
def test_a_pattern_that_cannot_be_read(stats: Any, said: str) -> None:
    stops(lambda: add(stats=stats), "add_numbers", said)


# ---- where a number stands


def test_the_names_of_the_columns() -> None:
    assert content(add(columns=None)) == content(add())
    other = OWN.rename(columns={"arm": "TRT"})
    assert content(add(frame=other, columns="TRT")) == content(add())
    stops(lambda: add(frame=other, columns=None), "columns='arm'", "'TRT'")
    stops(lambda: add(columns="arms"), "no variable 'arms'", "'arm'")
    one = ts.table(SUBJECTS, id="id")
    stops(lambda: add(one), "one column for all subjects")


def test_the_value_of_the_data_or_the_printed_heading() -> None:
    def study() -> Any:
        levels = {"arm": {"Old": "Placebo", "New": "Drug"}}
        return safety(levels=levels).table()

    wanted = ["9.6 (2.10)", "11.0 (3.00)"]
    assert row(only_page(add(study())), "Cmax") == wanted
    printed = OWN.replace({"Placebo": "Old", "Drug": "New"})
    assert row(only_page(add(study(), printed)), "Cmax") == wanted
    stops(
        lambda: add(frame=OWN.replace("Drug", "Drgu")),
        "holds 'Drgu'",
        "Did you mean 'Drug'",
    )


def test_the_total_column() -> None:
    frame = pd.concat([OWN, OWN[1:3].assign(arm="Total", mean=[7, 8])])
    page = only_page(add(safety().table(total="Total"), frame))
    assert row(page, "Cmax") == ["9.6 (2.10)", "11.0 (3.00)", "7.0 (3.00)"]


def both_sexes(**more: Any) -> pd.DataFrame:
    return pd.concat([OWN.assign(sex="F"), OWN.assign(sex="M", mean=1, sd=2)])


def test_pages_and_sections() -> None:
    first, second = add(safety().table(pages="sex"), both_sexes()).pages
    assert row(first, "Cmax") == ["9.6 (2.10)", "11.0 (3.00)"]
    assert row(second, "Cmax") == ["1.0 (2.00)", "1.0 (2.00)"]
    page = only_page(add(safety().table(row_groups="sex"), both_sexes()))
    assert blocks(page, "Cmax") == [["9.6 (2.10)", "11.0 (3.00)"], ["1.0 (2.00)"] * 2]


def visits(*days: str) -> pd.DataFrame:
    """The numbers of each day: 9.64, 11, 4.25 on the first, and one more each day."""
    frames = [OWN.assign(day=day, mean=OWN["mean"] + i) for i, day in enumerate(days)]
    return pd.concat(frames)


def test_sections_of_finished_numbers_have_no_n() -> None:
    """Nobody knows the subjects. It said (N=1), (N=2): the rows of the frame."""
    page = only_page(add(ts.table(), visits("Day 1", "Day 2"), row_groups="day"))
    assert page.rows == [
        ("Day 1", ["", ""]),
        ("Cmax", ["9.6 (2.10)", "11.0 (3.00)"]), ("AUC", ["NE", "4.3 (NE)"]),
        ("Day 2", ["", ""]),
        ("Cmax", ["10.6 (2.10)", "12.0 (3.00)"]), ("AUC", ["NE", "5.3 (NE)"]),
    ]  # fmt: skip
    for beside in (False, True):
        table = ts.table(stats_in_columns=beside)
        table = add(table, visits("Day 1", "Day 2"), row_groups="day")
        assert "N=" not in str(table)
    both = add(add(ts.table()), visits("Day 1", "Day 2"), row_groups="day")
    assert "N=" not in str(both)
    assert labels(only_page(both))[:4] == ["Cmax", "AUC", "Day 1", "Cmax"]


def test_each_step_of_finished_numbers_has_its_own_sections() -> None:
    first = add(ts.table(), visits("Day 1"), row_groups="day")
    later = visits("Day 2").replace({"label": {"Cmax": "Cmin"}})
    page = only_page(add(first, later, row_groups="day"))
    found = [(name, cells) for name, cells in page.rows if name.startswith("C")]
    assert found == [
        ("Cmax", ["9.6 (2.10)", "11.0 (3.00)"]),
        ("Cmin", ["9.6 (2.10)", "11.0 (3.00)"]),
    ]
    assert [x for x in labels(page) if x.startswith("Day")] == ["Day 1", "Day 2"]


def test_sections_are_columns_of_the_finished_numbers() -> None:
    table = safety().table().add_summary("age", stats="mean")
    page = only_page(add(table, visits("Day 2", "Day 1"), row_groups="day"))
    assert page.rows == [
        ("age, mean", ["69.0", "66.0"]),
        ("Day 2", ["", ""]),
        ("Cmax", ["9.6 (2.10)", "11.0 (3.00)"]), ("AUC", ["NE", "4.3 (NE)"]),
        ("Day 1", ["", ""]),
        ("Cmax", ["10.6 (2.10)", "12.0 (3.00)"]), ("AUC", ["NE", "5.3 (NE)"]),
    ]  # fmt: skip
    assert n_of(page) == {"Placebo": 4, "Drug": 5}
    first = add(safety().table(), visits("Day 1"), row_groups="day")
    assert n_of(only_page(first)) == {"Placebo": 4, "Drug": 5}
    again = only_page(first.add_summary("age", stats="mean"))
    assert row(again, "age") == ["69.0", "66.0"]


def test_an_unknown_section_or_treatment_of_the_numbers_stops() -> None:
    table = safety().table()
    days = visits("Day 1")
    stops(lambda: add(table, days, row_groups="visit"), "no variable 'visit'", "day")
    other = days.replace({"arm": {"Drug": "Other"}})
    stops(
        lambda: add(table, other, row_groups="day"), "'Other'", "no such value of arm"
    )
    more = add(table.add_summary("age", stats="mean"), other, row_groups="day")
    stops(lambda: more, "'Other'", "no such value of arm")


def test_sections_of_the_numbers_on_each_page() -> None:
    women, men = visits("Day 1", "Day 2"), visits("Day 2")
    frame = pd.concat([women.assign(sex="F"), men.assign(sex="M")])
    table = add(safety().table(pages="sex"), frame, row_groups="day")
    first, second = table.pages
    assert labels(first) == ["Day 1", "Cmax", "AUC", "Day 2", "Cmax", "AUC"]
    assert labels(second) == ["Day 2", "Cmax", "AUC"]


def test_subgroups_have_an_empty_name_for_all_subjects() -> None:
    frame = pd.concat([both_sexes(), OWN.assign(sex=None, mean=5, sd=1)])
    page = only_page(add(safety().table(subgroups="sex"), frame))
    assert blocks(page, "Cmax") == [
        ["5.0 (1.00)"] * 2,
        ["9.6 (2.10)", "11.0 (3.00)"],
        ["1.0 (2.00)"] * 2,
    ]


@pytest.mark.parametrize("word", ["pages", "row_groups", "subgroups"])
def test_a_place_that_the_frame_does_not_name_stops(word: str) -> None:
    stops(
        lambda: add(safety().table(**{word: "sex"})),
        f"{word}='sex'",
        "your numbers have no variable sex",
    )


def test_a_page_that_the_table_does_not_have_stops() -> None:
    frame = both_sexes().replace({"sex": {"M": "X"}})
    stops(lambda: add(safety().table(pages="sex"), frame), "sex of your numbers", "'X'")


def test_a_row_without_a_place_stops() -> None:
    # No woman of these three is from Japan, so her page has no such section
    three = SUBJECTS[SUBJECTS["id"].isin(["S01", "S02", "S03"])]
    own = OWN[:1].assign(sex="F", country="Japan")
    table = ts.table(three, id="id", columns="arm", pages="sex", row_groups="country")
    stops(
        lambda: add(table, own),
        "1 row of your numbers has no place",
        "country 'Japan'",
        "label 'Cmax'",
    )


def test_two_rows_for_one_cell_stop() -> None:
    stops(
        lambda: add(frame=pd.concat([OWN, OWN])),
        "2 rows of your numbers belong to one cell, 'Cmax', 'Placebo'",
        "Keep one",
    )
    weeks = pd.concat([OWN.assign(week=1), OWN.assign(week=2)])
    stops(lambda: add(frame=weeks), "week tells them apart", "rows=")
    page = only_page(add(frame=weeks, rows=["label", "week"]))
    assert labels(page) == ["Cmax", "1", "2", "AUC", "1", "2"]


def test_a_place_without_a_name_stops() -> None:
    stops(lambda: add(frame=OWN.assign(label=["a", None, "b", "c"])), "label.*empty")
    stops(lambda: add(frame=OWN.replace({"arm": {"Drug": None}})), "arm is empty in 2")


def test_rows_inside_each_other() -> None:
    frame = pd.DataFrame(
        [
            ("Allergy", None, "Drug", 3),
            ("Allergy", "Rash", "Drug", 2),
            ("Allergy", "Rash", "Placebo", 1),
            ("Skin", "Itch", "Drug", 4),
        ],
        columns=["class", "term", "arm", "n"],
    )
    made = add(frame=frame, rows=["class", "term"], stats="n")
    assert [(a, [*b]) for a, b in only_page(made).rows] == [
        ("Allergy", ["", "3"]),
        ("Rash", ["1", "2"]),
        ("Skin", ["", ""]),
        ("Itch", ["", "4"]),
    ]
    assert "\n  Rash " in str(made)  # it stands inside
    data = made.numbers
    assert [*zip(data["column"], data["level"], strict=True)] == [
        ("class", "Allergy"),
        ("term", "Rash"),
        ("term", "Rash"),
        ("term", "Itch"),
    ]


def test_what_is_needed() -> None:
    stops(lambda: add(rows=None), "name the variable with the text of the rows")
    stops(lambda: add(rows="lab"), "no variable 'lab'", "'label'")
    stops(lambda: add(frame=OWN[:0]), "your data frame has no rows")
    stops(lambda: add(frame="own.csv"), "data frame of pandas, Polars or PyArrow")


# ---- a table without data


def test_a_table_of_finished_numbers_only() -> None:
    made = add(ts.table())
    page = only_page(made)
    assert [heading(c) for c in page.columns] == [("Placebo",), ("Drug",)]
    assert "N=" not in everything(page)
    assert row(page, "Cmax") == ["9.6 (2.10)", "11.0 (3.00)"]
    assert [*page.notes] == [ALONE, "Abbreviation: NE, not estimable."]


def test_the_headings_stand_in_the_order_of_the_frame() -> None:
    page = only_page(add(ts.table(), OWN[1:]))
    assert [heading(c) for c in page.columns] == [("Drug",), ("Placebo",)]
    page = only_page(add(ts.table(), OWN[::-1]))
    assert labels(page) == ["AUC", "Cmax"]


def test_one_column_without_a_heading() -> None:
    page = only_page(add(ts.table(), OWN[1:3], columns=None))
    assert row(page, "Cmax") == ["11.0 (3.00)"]
    stops(lambda: add(ts.table(), columns=None), "one cell", "arm tells them apart")


def test_the_statistics_beside_each_other() -> None:
    made = ts.table(stats_in_columns=True)
    page = only_page(add(made, OWN[1:3], columns=None, stats=["mean", "{sd:.1f}"]))
    assert [c[-1] for c in page.columns] == ["Mean", "SD"]
    assert row(page, "Cmax") == ["11.00", "3.0"]
    page = only_page(add(made, stats=["{mean:.0f}", "{sd:.1f}"]))
    assert [heading(c) for c in page.columns] == [
        ("Placebo", "Mean"), ("Placebo", "SD"), ("Drug", "Mean"), ("Drug", "SD"),
    ]  # fmt: skip


def test_a_second_frame() -> None:
    more = OWN.assign(label="Half-life")[:2]
    page = only_page(add(add(ts.table()), more))
    assert labels(page) == ["Cmax", "AUC", "Half-life"]
    stops(
        lambda: add(add(ts.table()), OWN.replace("Drug", "New")),
        "holds 'New'",
        "'Placebo', 'Drug'",
    )


def test_what_a_table_without_data_cannot_do() -> None:
    for step in ("add_count", "add_summary", "add_rate"):
        stops(
            lambda s=step: getattr(ts.table(), s)("arm"),
            f"{step}.*without data calculates nothing",
            "add_numbers",
        )
    stops(ts.table, "no rows yet", "add_numbers")
    for word in ("columns", "pages", "row_groups", "subgroups", "total", "id"):
        stops(lambda w=word: ts.table(**{w: "arm"}), f"{word}= needs data")
    stops(lambda: ts.table(SUBJECTS), 'id="id"')


def test_explain_gives_the_row_of_the_frame() -> None:
    for table in (safety().table(), ts.table()):
        found = add(table).explain("Cmax", "Drug")
        lines = found.text.split("\n")
        assert lines[0] == "Cmax | Drug: 11.0 (3.00)"
        assert lines[1].startswith("Calculated outside this table.")
        assert "mean = 11 (brought in)" in lines
        assert not any("Subject data" in line for line in lines)
        assert [*found.records.itertuples(index=False, name=None)] == [
            ("Cmax", "Drug", 11, 3)
        ]


def test_polars_gives_the_same() -> None:
    frame = pl.from_pandas(OWN)
    assert content(add(frame=frame)) == content(add())
    assert content(add(ts.table(), frame)) == content(add(ts.table()))


def test_a_missing_number_is_null_in_polars_and_nan_in_pandas() -> None:
    """NaN is larger than every number in Polars, so a filter would keep it."""
    data = {"id": range(6), "group": list("aaabbb"), "x": [1, 2, 3, 4, 5, 9]}

    def numbers(frame: Any) -> Any:
        study = ts.subject_data(frame(data), id="id", by="group")
        table = study.table().add_count(rows="Any").add_summary("x", stats="mean")
        return table.numbers

    made, before = numbers(pl.DataFrame), numbers(pd.DataFrame)
    names = ["value", "count", "denominator", "confidence"]
    assert made.select(names).dtypes == [pl.Float64] * 4
    assert made.select(pl.col(names).null_count()).row(0) == (0, 2, 2, 6)
    assert made.filter(pl.col("count") > 100).is_empty()
    assert before[names].dtypes.tolist() == ["float64"] * 4
    assert before[names].isna().sum().tolist() == [0, 2, 2, 6]
    assert set(before["method"]) == set(made["method"]) == {""}


def test_a_step_does_not_change_the_table_before_it() -> None:
    empty = ts.table()
    first = add(empty)
    before = content(first)
    add(first, OWN.assign(label="Other"))
    assert content(first) == before
    stops(lambda: empty, "no rows yet")


def test_beside_counts_and_rates_of_events() -> None:
    made = safety().table(EVENTS).add_count("class")
    page = only_page(add(made))
    assert row(page, "Allergy") == ["3 (75.0)", "2 (40.0)"]
    assert row(page, "Cmax") == ["9.6 (2.10)", "11.0 (3.00)"]


def test_saved_as_a_file(tmp_path: Path) -> None:
    pytest.importorskip("tabreport")
    add(ts.table()).title("Table 1", "Exposure").save(tmp_path / "own.docx")
    with zipfile.ZipFile(tmp_path / "own.docx") as file:
        names = [n for n in file.namelist() if n.endswith(".xml")]
        text = "".join(file.read(n).decode() for n in names)
    for wanted in ("11.0", "Cmax", "Placebo", ALONE):
        assert wanted in text


def test_a_number_without_a_result_is_null_in_polars() -> None:
    """One subject has no sd and no difference to test. By hand: 2 has the sd 1."""
    data = {"id": range(4), "group": list("aaab"), "x": [1, 2, 3, 4]}
    study = ts.subject_data(pl.DataFrame(data), id="id", by="group")
    table = (
        study.table().add_summary("x", stats="sd").add_comparison("p", reference="a")
    )
    made = table.numbers
    rows = made.select("statistic", "group", "value").rows()
    assert [value for statistic, group, value in rows if statistic == "sd"] == [1, None]
    assert [value for statistic, _, value in rows if statistic == "p"] == [None]
    assert made.filter(pl.col("value") > 100).is_empty()
