"""What the rows and blocks of counted tables are, recounted by pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabular_summary as ts

R = np.random.default_rng(7)
PEOPLE = pd.DataFrame(
    {"id": range(40), "arm": ["A", "B"] * 20, "region": R.choice(["N", "S", "W"], 40)}
)
TRIAL = ts.subject_data(PEOPLE, id="id", by="arm")
EVENTS = pd.DataFrame(
    {
        "id": R.integers(0, 40, 90),
        "body": R.choice(["Skin", "Head", "Eyes"], 90, p=[0.5, 0.3, 0.2]),
        "grade": R.choice(["mild", "severe", None], 90),
    }
)
EVENTS["term"] = EVENTS["body"] + R.choice([" pain", " itch", " burn"], 90)
FULL = EVENTS.merge(PEOPLE, on="id")
N = PEOPLE["arm"].value_counts()


def cell(rows: pd.DataFrame, arm: str, whole: int | None = None) -> str:
    n = rows[rows["arm"] == arm]["id"].nunique()
    whole = int(N[arm]) if whole is None else whole
    return f"{n} ({100 * n / whole:.1f})" if n else "0"


def names(table: ts.Result) -> list[str]:
    return [str(x).strip() for x in table.frame.iloc[:, 0]]


def test_one_row_above_all_blocks() -> None:
    table = TRIAL.counts(
        EVENTS, "term", within="body",
        top_rows={"Any event": "overall", "In this class": "any"},
    )  # fmt: skip
    rows = names(table)
    assert rows[0] == "Any event"
    assert rows.count("Any event") == 1
    assert rows.count("In this class") == 3
    assert table.cell("Any event", "A") == cell(FULL, "A")
    for body in ("Skin", "Head", "Eyes"):
        own = FULL[FULL["body"] == body]
        assert table.cell(f"{body} > In this class", "B") == cell(own, "B")
    alone = TRIAL.counts(EVENTS, "body", top_rows={"Any event": "overall"})
    assert alone.cell("Any event", "A") == cell(FULL, "A")


def test_the_blocks_stand_in_the_order_of_sort() -> None:
    table = TRIAL.counts(EVENTS, "term", within="body", sort={"body": "subjects"})
    count = FULL.groupby("body")["id"].nunique().sort_values(ascending=False)
    assert count.is_unique
    assert [x for x in names(table) if x in count.index] == [*count.index]


def test_missing_first_or_last() -> None:
    first = TRIAL.counts(EVENTS, "grade", sort=["missing", "subjects"])
    last = TRIAL.counts(EVENTS, "grade")
    assert names(first)[0] == names(last)[-1] == "Missing"
    assert first.cell("Missing", "A") == cell(FULL[FULL["grade"].isna()], "A")


def test_rows_are_counted_with_a_unit() -> None:
    doses = pd.DataFrame(
        {"id": R.integers(0, 40, 120), "taken": R.choice(["Full", "Part"], 120)}
    )
    table = TRIAL.counts(doses, "taken", unit="doses", percent_of="any event")
    full = doses.merge(PEOPLE, on="id")
    for arm in ("A", "B"):
        own = full[full["arm"] == arm]
        n = int((own["taken"] == "Full").sum())
        assert table.cell("Full", arm) == f"{n} ({100 * n / len(own):.1f})"
    assert f"N = {N['A']}" in str(table)  # the heading still counts subjects
    assert "n = number of doses." in table.notes
    assert "Percentages are based on all doses in the group." in table.notes
    assert not [x for x in table.notes if "subject" in x.split("Abbrev")[0]]
    for step in (lambda: table.compare("A"), table.p_values):
        with pytest.raises(ts.InputError, match="not independent"):
            step()
    once = doses.drop_duplicates("id")
    one = TRIAL.counts(once, "taken", unit="doses", percent_of="any event")
    people = TRIAL.counts(once, "taken", percent_of="any event")
    assert one.compare("A").frame.equals(people.compare("A").frame)


def test_groups_below_each_other_with_the_levels_in_columns() -> None:
    table = TRIAL.counts(
        EVENTS, ["body", "grade"], across="levels", place="below", missing=False
    )
    assert [*table.frame.columns[-2:]] == ["mild", "severe"]
    for body in ("Skin", "Head"):
        for arm in ("A", "B"):
            for grade in ("mild", "severe"):
                own = FULL[(FULL["body"] == body) & (FULL["grade"] == grade)]
                row = f"{body} > {arm} (N = {N[arm]})"
                assert table.cell(row, grade) == cell(own, arm)


REASONS = pd.DataFrame(
    {
        "id": range(12),
        "arm": ["A", "B"] * 6,
        "reason": ["Event"] * 5 + ["Choice"] * 5 + ["Lost"] * 2,
        "detail": ["related", "related", "other", "other", "other",
                   "moved", "moved", "other", "tired", "tired", None, None],
    }
)  # fmt: skip


def test_levels_below_their_own_row_only() -> None:
    said = {
        "reason": ["Event", "Choice", "Lost"],
        "detail": {
            "Event": {"Related": "related", "Not related": "none", "Other": "other"},
            "Choice": {"Moved": "moved", "Tired": "tired"},
        },
    }
    table = ts.counts(
        REASONS, ["reason", "detail"], id="id", by="arm", levels=said, missing=False
    )
    assert names(table) == [
        "Event", "Related", "Not related", "Other", "Choice", "Moved", "Tired", "Lost",
    ]  # fmt: skip
    assert table.cell("Not related", "A") == "0"
    own = REASONS[(REASONS["reason"] == "Choice") & (REASONS["detail"] == "tired")]
    n = int((own["arm"] == "A").sum())
    assert table.cell("Tired", "A") == f"{n} ({100 * n / 6:.1f})"
    # "other" is a level of another reason: the reader learns that a row is not there
    assert "Not shown: 1 row with another value of detail (other)." in table.notes
    with pytest.raises(ts.InputError, match="some levels of detail"):
        mixed = {"Event": {"Related": "related"}, "Other": "other"}
        ts.counts(
            REASONS, ["reason", "detail"], id="id", levels={"detail": mixed}
        )  # fmt: skip


LABS = pd.DataFrame(
    [
        (who, test, visit, value)
        for who in range(6)
        for test, visit, value in (
            ("Glucose", 1, "low" if who < 2 else "normal"),
            ("Glucose", 2, "normal"),
            ("Protein", 1, "trace" if who == 5 else "negative"),
            ("Protein", 2, "negative"),
        )
    ],
    columns=["id", "test", "visit", "result"],
)
KINDS = {"result": ["low", "normal", "high", "negative", "trace"]}


@pytest.mark.parametrize("call", ["counts", "summary", "crosstab"])
def test_a_block_prints_the_levels_of_its_kind(call: str) -> None:
    """Glucose is never negative, and "high" that nobody has is said in a warning."""
    first = LABS[LABS["visit"] == 1]
    options: Any = {"within": "test", "levels": KINDS}
    with pytest.warns(ts.SummaryWarning, match="nobody has 'high'"):
        if call == "counts":
            table = TRIAL.counts(first, "result", **options)
        elif call == "summary":
            table = TRIAL.summary(first, "result", **options)
        else:
            wide = first.assign(second=LABS[LABS["visit"] == 2]["result"].to_numpy())
            table = TRIAL.crosstab(wide, rows="result", columns="second", **options)
    rows = names(table)
    glucose = rows[rows.index("Glucose") : rows.index("Protein")]
    protein = rows[rows.index("Protein") :]
    assert {"low", "normal"} <= {*glucose}
    assert not {"negative", "trace", "high"} & {*glucose}
    assert {"negative", "trace"} <= {*protein}
    assert not {"low", "normal"} & {*protein}


@pytest.mark.parametrize("call", ["counts", "summary", "crosstab"])
def test_blocks_of_one_kind_print_every_listed_level(call: str) -> None:
    labs = LABS[(LABS["test"] == "Glucose")]
    levels = {"result": ["low", "normal", "high"]}
    options: Any = {"within": "visit", "levels": levels}
    if call == "counts":
        table = TRIAL.counts(labs, "result", **options)
    elif call == "summary":
        table = TRIAL.summary(labs, "result", **options)
    else:
        both = labs.assign(after="normal")
        table = TRIAL.crosstab(both, rows="result", columns="after", **options)
    rows = names(table)
    for level in ("low", "normal", "high"):
        assert rows.count(level) == 2


def test_known_and_missing_for_some_columns() -> None:
    data = PEOPLE.assign(
        smoker=[None, "yes", "no", "no"] * 10, drinker=["yes", None, "no", "no"] * 10
    )
    table = ts.summary(
        data, ["smoker", "drinker"], id="id", by="arm", known=["smoker"],
        missing=["drinker"],
    )  # fmt: skip
    rows = names(table)
    smoker, drinker = (
        rows[: rows.index("drinker, n (%)")],
        rows[rows.index("drinker, n (%)") :],
    )
    assert "n" in smoker
    assert "Missing" not in smoker
    assert "n" not in drinker
    assert "Missing" in drinker
    n = int(data[data["arm"] == "A"]["smoker"].notna().sum())
    assert table.cell("n", "A") == str(n)
    with pytest.raises(ts.InputError, match="smokr"):
        ts.summary(data, ["smoker"], id="id", by="arm", known=["smokr"])


def test_a_block_without_a_frequent_term_goes() -> None:
    few = pd.concat(
        [EVENTS, pd.DataFrame({"id": [1], "body": "Ears", "term": "Ear pain"})]
    )
    table = TRIAL.counts(few, "term", within="body", at_least=3)
    count = few.merge(PEOPLE).groupby(["body", "term", "arm"])["id"].nunique()
    kept = count[count >= 3].reset_index()
    rows = names(table)
    assert {x for x in rows if x in {*few["body"]}} == {*kept["body"]}
    assert {x for x in rows if x in {*few["term"]}} == {*kept["term"]}
    assert "Ears" not in rows


def test_an_amount_can_have_several_rows_for_a_subject() -> None:
    """The amounts of all rows are added up; the subject counts once in each row."""
    bills = pd.DataFrame({"id": [0, 0, 1, 2, 3, 3], "drug": list("XYXYXX")})
    bills["cost"] = [10.0, 20.0, 5.0, 40.0, 1.0, 2.0]
    table = TRIAL.summary(bills, "drug", sum_of="cost").stats(
        categories=["n: n", "sum: sum", "share: percent of sum"]
    )
    full = bills.merge(PEOPLE, on="id")
    for drug in ("X", "Y"):
        for arm in ("A", "B"):
            whole = full[full["arm"] == arm]
            own = whole[whole["drug"] == drug]
            share = 100 * own["cost"].sum() / whole["cost"].sum()
            assert table.cell(f"{drug} > n", arm) == str(own["id"].nunique())
            assert float(table.cell(f"{drug} > sum", arm) or 0) == own["cost"].sum()
            assert float(table.cell(f"{drug} > share", arm) or 0) == round(share, 1)


def test_the_note_names_both_bases() -> None:
    table = TRIAL.counts(
        EVENTS, ["body", "grade"], highest="grade", percent_of="body",
        levels={"grade": ["mild", "severe"]}, missing=False,
        where={"grade": ["mild", "severe"]}, top_rows={"Any": "any"},
    ).stats("n/N (%)")  # fmt: skip
    known = FULL[FULL["grade"].notna()]
    n = known[known["arm"] == "A"]["id"].nunique()
    assert table.cell("Any", "A") == f"{n}/{N['A']} ({100 * n / N['A']:.1f})"
    assert "Any: percentages are based on all subjects in the group." in table.notes


@pytest.mark.parametrize("label", ["Highest grade", "Maximum grade", "Grade"])
def test_the_note_of_the_highest_value_says_highest_once(label: str) -> None:
    table = TRIAL.counts(
        EVENTS, {"grade": label}, highest="grade", levels={"grade": ["mild", "severe"]}
    )
    (note,) = [x for x in table.notes if x.startswith("Each subject is counted once")]
    assert note.lower().count("highest") == 1
    assert "maximum" not in note.lower()


def test_a_name_for_the_first_statistic_of_a_category() -> None:
    stats = ["Subjects: n", "Share: %"]
    flat = TRIAL.counts(EVENTS, "body").stats(stats)
    rows = names(flat)
    assert rows.count("Subjects") == rows.count("Share") == 3
    own = FULL[FULL["body"] == "Skin"]
    n = own[own["arm"] == "A"]["id"].nunique()
    assert flat.cell("Skin > Subjects", "A") == str(n)
    summary = ts.summary(PEOPLE, "region", id="id", by="arm").stats(categories=stats)
    n = int(((PEOPLE["arm"] == "A") & (PEOPLE["region"] == "N")).sum())
    assert summary.cell("N > Subjects", "A") == str(n)
    twice = pd.concat([PEOPLE.assign(visit=v) for v in (1, 2)])
    visits = ts.over_time(twice, "region", time="visit", id="id", by="arm")
    assert visits.stats(categories=stats).cell("2 > N > Subjects", "A") == str(n)


def test_an_outer_row_can_be_a_heading_alone() -> None:
    table = TRIAL.counts(EVENTS, ["body", "term"]).stats({"body": None})
    (row,) = [x for x in str(table).splitlines() if x.strip() == "Skin"]
    assert row
    own = FULL[FULL["term"] == "Skin pain"]
    assert table.cell("Skin pain", "A") == cell(own, "A")


def test_the_rows_of_a_crosstab_have_their_own_n() -> None:
    """The region is a column of the subjects, so each region has an N."""
    start = PEOPLE["id"] % 5 < 3
    shift = pd.DataFrame({"id": PEOPLE["id"][start], "after": "high"})
    people = PEOPLE.assign(region=PEOPLE["region"].where(PEOPLE["id"] != 1))
    table = ts.subject_data(people, id="id").crosstab(
        shift, rows="region", columns="after"
    )
    for region in ("N", "S", "W"):
        size = int((people["region"] == region).sum())
        n = int((people["region"][start] == region).sum())
        assert table.cell(f"{region} (N = {size})", "All | high") == (
            f"{n} ({100 * n / 40:.1f})"
        )
    assert "Missing (N = 1)" in names(table)
    grouped = TRIAL.crosstab(shift, rows="region", columns="after")
    assert "N" in names(grouped)  # one name for two arms has no single N
