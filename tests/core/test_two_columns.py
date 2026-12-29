"""Two columns in by=, when a subject has rows in several groups."""

import pandas as pd
import pytest

import tabular_summary as ts

doses = pd.DataFrame(
    {
        "ID": [1, 2, 3, 1, 2, 3],
        "SEX": ["F", "M", "M", "F", "M", "M"],
        "PERIOD": ["P1", "P1", "P1", "P2", "P2", "P2"],
        "DOSE": ["50", "100", "50", "100", "50", "100"],
        "AVAL": [1, 200, 3, 100, 2, 300],
        "VISIT": ["Day 1"] * 6,
    }
)
right = {
    "P1 | 50": ("2", "2.0"),
    "P1 | 100": ("1", "200.0"),
    "P2 | 50": ("1", "2.0"),
    "P2 | 100": ("2", "200.0"),
}


@pytest.mark.parametrize("kind", ["summary", "over_time"])
def test_a_value_counts_only_in_its_own_group(kind):
    if kind == "summary":
        table = ts.summary(doses, ["AVAL"], id="ID", by=["PERIOD", "DOSE"])
    else:
        table = ts.over_time(
            doses, "AVAL", time="VISIT", id="ID", by=["PERIOD", "DOSE"]
        )
    frame = table.stats(["n", "mean"]).frame.tail(2)
    assert {k: tuple(frame[k]) for k in right} == right


def test_only_the_second_column_changes_within_a_subject():
    table = ts.summary(doses, ["AVAL"], id="ID", by=["SEX", "PERIOD"], total=True)
    frame = table.stats(["n", "mean"]).frame.tail(2)
    assert [*frame["F | P1"]] == ["1", "1.0"]
    assert [*frame["M | P2"]] == ["2", "151.0"]
    assert [*frame["Total | P2"]] == ["3", "134.0"]


def test_a_combination_without_rows_has_nobody():
    fixed = doses.assign(DOSE=["50"] * 3 + ["100"] * 3)
    table = ts.counts(fixed, "SEX", id="ID", by=["PERIOD", "DOSE"], out_of=fixed)
    assert table.cell("M", "P1 | 50") == "2 (66.7)"
    assert table.cell("M", "P1 | 100") == "0"


def test_joined_groups_and_two_columns():
    table = ts.summary(
        doses, ["AVAL"], id="ID", by=["DOSE", "PERIOD"], pool={"Any": ["50", "100"]}
    ).stats(["n", "mean"])
    frame = table.frame.tail(2)
    assert [*frame["Any | P1"]] == ["3", "68.0"]
    assert [*frame["Any | P2"]] == ["3", "134.0"]


def test_events_must_say_the_second_column():
    events = pd.DataFrame({"ID": [1, 2], "TERM": ["Rash", "Rash"]})
    with pytest.raises(ts.InputError, match="more than one PERIOD"):
        ts.counts(events, "TERM", id="ID", by=["SEX", "PERIOD"], out_of=doses)


def test_events_need_only_what_is_not_known():
    """With the period, the subjects table says which dose it was."""
    events = pd.DataFrame({"ID": [1, 2], "TERM": ["Rash"] * 2, "PERIOD": ["P1"] * 2})
    table = ts.counts(events, "TERM", id="ID", by=["PERIOD", "DOSE"], out_of=doses)
    assert table.cell("Rash", "P1 | 50") == "1 (50.0)"
    assert table.cell("Rash", "P1 | 100") == "1 (100)"
    assert table.cell("Rash", "P2 | 100") == "0"


def test_events_must_say_the_period_also_if_only_one_is_shown():
    events = pd.DataFrame({"ID": [1, 2], "TERM": ["Rash", "Rash"]})
    shown = {"PERIOD": ["P1"]}
    with pytest.raises(ts.InputError, match="more than one PERIOD"):
        ts.counts(
            events, "TERM", id="ID", by=["SEX", "PERIOD"], out_of=doses, levels=shown
        )
