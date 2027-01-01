"""Messages, notes and levels that a person who wrote the guide fell over."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import (
    EVENTS,
    SEVERITY,
    SUBJECTS,
    everything,
    labels,
    only_page,
    pilot,
    row,
    safety,
    stops,
)

import tabsummary as ts

# ---- one value for each subject


def test_the_note_names_the_order_that_the_user_wrote() -> None:
    table = safety().table(EVENTS, per_subject={"sev": ["SEVERE", "MODERATE", "MILD"]})
    page = only_page(table.add_count("sev"))
    said = (
        "Each subject is counted once, at the last value in this order: "
        "SEVERE, MODERATE, MILD."
    )
    assert said in page.notes
    assert "highest" not in everything(page)
    # S01 has a mild event beside a severe one, S04 only a moderate one
    assert row(page, "MILD") == ["3 (75.0)", "2 (40.0)"]


def test_the_order_in_the_note_has_the_words_of_the_table() -> None:
    names = {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}
    table = safety().table(
        EVENTS, per_subject={"sev": SEVERITY}, levels={"sev": names},
        labels={"sev": "Severity"},
    )  # fmt: skip
    notes = only_page(table.add_count("sev")).notes
    assert (
        "Each subject is counted once for severity, at the last value in this order: "
        "Mild, Moderate, Severe."
    ) in notes


def test_highest_keeps_its_note() -> None:
    table = safety().table(EVENTS, per_subject={"grade": "highest"},
                           labels={"grade": "Grade"}).add_count("grade")  # fmt: skip
    assert "Each subject is counted at the highest level." in only_page(table).notes


def test_a_text_that_would_count_twice_shows_the_list_to_write() -> None:
    table = safety().table(EVENTS, columns=["arm", "sev"])
    stops(
        lambda: table.add_count("term"),
        r"per_subject=\{'sev': \[\.\.\.\]\}", "lowest first. From A to Z",
        r"\{'sev': \"each\"\}",
    )  # fmt: skip
    with pytest.raises(ts.InputError) as found:
        _ = table.add_count("term").pages
    assert "highest" not in str(found.value)
    number = safety().table(EVENTS, columns=["arm", "grade"]).add_count("term")
    stops(lambda: number, r"per_subject=\{'grade': \"highest\"\}")


# ---- levels of the subject data


LAB = pd.DataFrame(
    {
        "id": ["S01", "S02", "S05", "S05"],
        "visit": ["Week 2", "Week 10", "Week 2", "Week 10"],
        "visit_n": [2, 10, 2, 10],
        "value": [1.0, 2.0, 3.0, 4.0],
    }
)


EACH = {"visit": "each"}


def by_visit(**words: Any) -> Any:
    levels = {"arm": ["Placebo", "Drug"], "visit": "visit_n"}
    return safety(levels=levels, **words)


def test_levels_of_the_subject_data_wait_for_the_tables_that_have_the_column() -> None:
    page = only_page(by_visit().table().add_count("sex"))
    assert row(page, "F") == ["2 (50.0)", "3 (60.0)"]
    assert labels(only_page(by_visit().table(EVENTS).add_count("class")))[0]
    page = only_page(by_visit().table(LAB, per_subject=EACH).add_count("visit"))
    assert labels(page) == ["Week 2", "Week 10"]


def test_each_part_uses_the_levels_that_it_has_columns_for() -> None:
    table = by_visit().table().add_part("Start").add_count("sex")
    table = table.add_part("Visits", data=LAB, per_subject=EACH).add_count(
        "visit", stats="n"
    )
    said = labels(only_page(table))
    assert said.index("Week 2") < said.index("Week 10")


def test_levels_of_the_subject_data_keep_their_checks_where_they_are_used() -> None:
    data = LAB.assign(visit_n=[2, 10, 3, 10])
    stops(lambda: by_visit().table(data, sections="visit").add_summary("value"),
          "'Week 2' of visit has 2 values in visit_n")  # fmt: skip
    stops(lambda: by_visit().table(data).add_count("visit"), "2 values in visit_n")
    stops(lambda: by_visit().table(data).add_count(label="A", where={"visit": "x"}),
          "2 values in visit_n")  # fmt: skip
    only = LAB.drop(columns="visit_n")
    stops(lambda: by_visit().table(only).add_count("visit"), "levels=", "visit_n")
    # nobody asks for the visit here
    page = only_page(by_visit().table(only).add_count(label="Any value"))
    assert page.rows[0][1] == ["2 (50.0)", "1 (20.0)"]


def test_levels_of_a_table_stop_at_a_column_that_no_part_has() -> None:
    for said in ("visit_n", ["a"], {"A": "a"}):
        table = safety().table(EVENTS, levels={"vsit": said})
        stops(lambda t=table: t.add_count("term"), "levels=", "'vsit'")  # type: ignore[misc]
    alone = ts.table(SUBJECTS, id="id", levels={"sx": ["F"]})
    stops(lambda: alone.add_count("sex"), "levels=", "Did you mean 'sex'")


def test_levels_of_a_table_may_belong_to_one_part() -> None:
    table = safety().table(levels={"visit": "visit_n"})
    table = table.add_part("Start").add_count("sex")
    table = table.add_part("Visits", data=LAB, per_subject=EACH).add_count(
        "visit", stats="n"
    )
    said = labels(only_page(table))
    assert said.index("Week 2") < said.index("Week 10")


# ---- names of statistics that other programs use


@pytest.mark.parametrize(
    ("said", "right"),
    [
        ("mean (std)", "sd"), ("mean (stddev)", "sd"),
        ("mean (standard deviation)", "sd"),
        ("mean (stderr)", "se"), ("mean (sem)", "se"), ("mean (standard error)", "se"),
        ("median (q25, q75)", "q1"), ("median (iqr, q75)", "q3"), ("avg", "mean"),
        ("average (sd)", "mean"), ("n, nmiss", "missing"), ("var", "variance"),
        ("mean (qrange)", "iqr"), ("median, minimum", "min"),
        ("skew", "skewness"), ("kurt", "kurtosis"),
        ("mean, lclm", "mean ci low"), ("mean, uclm", "mean ci high"),
        ("{mean:.1f} ({std:.2f})", "sd"), ("{mean:.1f}, {clm}", "mean ci"),
        ("median (lower quartile)", "q1"),
    ],
)  # fmt: skip
def test_the_names_of_other_programs_lead_to_ours(said: str, right: str) -> None:
    table = safety().table()
    stops(lambda: table.add_summary("age", stats=said), f"Did you mean '{right}'\\?")


def test_the_names_that_the_hints_show_are_read() -> None:
    page = only_page(safety().table().add_summary("age", stats="mean, mean ci low"))
    assert row(page, "age")[0].startswith("69.0, ")
    page = only_page(safety().table().add_summary("age", stats=["p25", "p75"]))
    assert len(page.rows) == 2


# ---- options of a model


def test_a_wrong_option_of_a_cox_model_stops() -> None:
    lung = ts.table(pilot("lung"), id="patient")

    def cox(**options: Any) -> Any:
        return lung.add_model(
            "cox", time="days", event={"died": 1}, predictors=["age"], classes=[],
            options=options,
        )  # fmt: skip

    for wrong in ("zzz", 7, "yes", None):
        stops(lambda w=wrong: cox(robust=w), "robust", "True")  # type: ignore[misc]
    stops(lambda: cox(strata=7), "strata", "name of a column")
    only_page(cox(robust=False))
