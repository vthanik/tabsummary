"""Rows of ``flags=`` with limits, ranges, and values that only the subjects have."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

SUBJECTS = pd.DataFrame(
    {
        "id": range(12),
        "arm": ["A", "B"] * 6,
        "age": [60, 64, 65, 66, 70, 74, 74.5, 75, 80, 59, 71, 62],
        "origin": ["HISPANIC OR LATINO"] * 3 + ["NOT HISPANIC OR LATINO"] * 9,
        "days": [365.25] * 12,
    }
)
TRIAL = ts.subject_data(SUBJECTS, id="id", by="arm")
LABS = pd.DataFrame(
    [
        (who, test, change)
        for who in range(12)
        for test, change in (("HGB", who - 5.0), ("PLAT", 5.0 - who))
    ],
    columns=["id", "test", "change"],
)
LABS.loc[(LABS["test"] == "HGB") & (LABS["id"] < 3), "change"] = np.nan
LABS.loc[(LABS["test"] == "PLAT") & (LABS["id"] == 7), "change"] = np.nan


def low(test: str) -> dict[str, Any]:
    return {"test": test, "change": "<0"}


def test_a_note_counts_the_subjects_without_a_value() -> None:
    one = TRIAL.counts(LABS, flags={"Low": low("HGB")}).stats("n/N (%)")
    assert one.cell("Low", "A") == "1/6 (16.7)"  # subject 4, and 0 and 2 stay in N
    lost = LABS[(LABS["test"] == "HGB") & LABS["change"].isna()]["id"].nunique()
    assert f"Percentages include {lost} subjects with missing change." in one.notes
    two = TRIAL.counts(LABS, flags={"Hb": low("HGB"), "Pl": low("PLAT")})
    said = "Percentages include subjects with missing change: Hb (3), Pl (1)."
    assert said in two.notes
    many = {
        f"{k} {i}": low(k) | {"change": f"<{i}"}
        for i in range(3)
        for k in ("HGB", "PLAT")
    }
    notes = TRIAL.counts(LABS, flags=many).notes
    said = "Percentages include subjects with missing change: 1 to 3 in 6 rows."
    assert said in notes


def test_no_note_if_nobody_without_a_value_is_in_100_percent() -> None:
    risk = {"Low": {"test": "HGB", "change": "!="}}
    table = TRIAL.counts(LABS, flags={"Low": low("HGB")}, at_risk=risk)
    assert not [x for x in table.notes if "include" in x]
    assert table.stats("n/N (%)").cell("Low", "A") == "1/4 (25.0)"
    again = pd.concat([LABS, LABS.dropna().assign(id=0)])  # another row has a value
    notes = TRIAL.counts(again, flags={"Low": low("HGB")}).notes
    assert "Percentages include 2 subjects with missing change." in notes
    plain = TRIAL.counts(LABS, flags={"Zero": {"test": "HGB", "change": 0}})
    assert not [x for x in plain.notes if "include" in x]
    counts = TRIAL.counts(LABS, flags={"Low": low("HGB")}).stats("n")
    assert not [x for x in counts.notes if "include" in x]


def test_one_note_for_all_rows_of_at_risk_with_the_same_column() -> None:
    flags = {"Low Hb": low("HGB"), "Low Pl": low("PLAT")}
    risk = {k: {"test": v["test"], "change": "!="} for k, v in flags.items()}
    table = TRIAL.counts(LABS, flags=flags, at_risk=risk, labels={"test": "Test"})
    notes = [x for x in table.notes if "based only on" in x]
    assert notes == [
        "Low Hb and Low Pl: percentages are based only on subjects with the same "
        "Test, change not missing."
    ]
    sexes = {"Low Hb": {"arm": "A"}, "Low Pl": {"arm": "B"}}
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        notes = TRIAL.counts(LABS, flags=flags, at_risk=sexes).notes
    assert len([x for x in notes if "based only on" in x]) == 2


def test_a_value_that_only_the_subjects_have_is_no_typing_mistake() -> None:
    events = SUBJECTS[SUBJECTS["id"] > 4][["id", "origin"]]
    name = "HISPANIC OR LATINO"
    rows = TRIAL.counts(events, flags={"Hispanic": {"origin": name}})
    assert rows.cell("Hispanic", "A") == "0"
    chosen = TRIAL.counts(events, where={"origin": name}, top_rows={"Any": "any"})
    assert chosen.cell("Any", "A") == "0"
    with pytest.raises(ts.InputError, match="Did you mean"):
        TRIAL.counts(events, flags={"Hispanic": {"origin": "NOT HISPANIC OR LATIN"}})


def test_a_range_is_read_as_its_limits() -> None:
    groups = {"60-64": range(60, 65), "65-74": range(65, 75), "75+": ">=75"}
    said = {"60-64": ">=60, <65", "65-74": ">=65, <75", "75+": ">=75"}
    table = TRIAL.summary("age", levels={"age": groups})
    assert table.frame.equals(TRIAL.summary("age", levels={"age": said}).frame)
    count = ((SUBJECTS["age"] >= 65) & (SUBJECTS["age"] < 75)).sum()
    everybody = ts.summary(SUBJECTS, "age", levels={"age": groups})
    everybody = everybody.stats(categories="n")
    assert everybody.cell("65-74", "All") == str(count)
    flags = TRIAL.counts(SUBJECTS[["id", "age"]], flags={"Mid": {"age": range(65, 75)}})
    own = SUBJECTS[SUBJECTS["arm"] == "A"]["age"]
    assert flags.stats("n").cell("Mid", "A") == str(((own >= 65) & (own < 75)).sum())
    for wrong in (range(60, 80, 5), range(5, 5)):
        with pytest.raises(ts.InputError, match="as a list, or a rule"):
            TRIAL.summary("age", levels={"age": {"X": wrong}})


def test_a_table_without_rows_compares_any_event() -> None:
    events = pd.DataFrame({"id": [1, 2, 3], "term": "Rash"})
    table = TRIAL.counts(events, "term", keep=lambda row: row.percent["A"] > 90)
    every = TRIAL.counts(events, "term", top_rows={"Any event": "any"})
    of_any = table.compare("A").frame
    assert len(of_any) == 1
    pd.testing.assert_frame_equal(of_any, every.compare("A").frame.iloc[:1])


def test_keep_reads_rates() -> None:
    events = pd.DataFrame({"id": [0, 0, 1, 2, 3], "term": ["Rash"] * 4 + ["Pain"]})
    options: Any = {"time_at_risk": "days", "time_unit": "days"}
    # One year for each of 6 subjects in a group. A has rash in 2 subjects, 3 times
    for rule, want in (
        (lambda row: row.rate["A"] > 33, ["Rash"]),
        (lambda row: row.rate["A"] > 34, []),
        (lambda row: row.event_rate["A"] >= 50 - 1e-9, ["Rash"]),
        (lambda row: max(row.rate.values()) > 16, ["Rash", "Pain"]),
    ):
        table = TRIAL.counts(events, "term", keep=rule, **options)
        kept = table.frame.iloc[:, 0].astype(str).str.strip().tolist()
        assert [x for x in kept if x in ("Rash", "Pain")] == want
    with pytest.raises(ts.InputError, match=r"row\.rate needs the time"):
        TRIAL.counts(events, "term", keep=lambda row: row.rate["A"] > 1)


def test_the_percent_of_a_row_has_no_note_about_missing_values() -> None:
    """Its 100% are the subjects of the row, and they all have the value."""
    data = pd.DataFrame({"id": range(4), "arm": list("AABB"), "value": [1, None, 3, 4]})
    options: Any = {
        "id": "id",
        "by": "arm",
        "out_of": data,
        "flags": {"Any": {"value": ">0"}},
    }
    whole = ts.counts(data, **options)
    row = ts.counts(data, percent_of="row", **options)
    note = "Percentages include 1 subject with missing value."
    assert note in whole.notes
    assert note not in row.notes
    assert row.cell("Any", "B") == "2 (66.7)"
