"""What the rows and blocks of counted tables are, recounted by pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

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
    first = TRIAL.counts(EVENTS, "grade", missing_first=True)
    last = TRIAL.counts(EVENTS, "grade")
    assert names(first)[0] == names(last)[-1] == "Missing"
    assert first.cell("Missing", "A") == cell(FULL[FULL["grade"].isna()], "A")


def test_the_heading_says_n_if_n_is_not_the_subjects() -> None:
    """The note explains n, so the table must show it. N counts the subjects."""
    more: dict[str, Any] = {"unit": "events"}
    table = TRIAL.counts(EVENTS, {"grade": "Grade"}, **more)
    assert table._board.cell_text == "n (%)"
    assert "n = number of events." in table.notes
    own = TRIAL.counts(EVENTS, {"grade": "Grade, n (%)"}, **more)
    assert own._board.cell_text == ""  # it stands above the rows already
    rows = table.stats(["Number: n", "Share: %"])
    assert "Counts are numbers of events." in rows.notes
    beside = TRIAL.counts(EVENTS, ["term", "grade"], across="levels", **more)
    assert "Counts are numbers of events." in beside.notes
    only = TRIAL.counts(EVENTS, "grade", percent_of="any event", **more).stats("n")
    assert "Percentages" not in " ".join(only.notes)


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
    assert "Not shown: 1 subject with another value of detail (other)." in table.notes
    with pytest.raises(ts.InputError, match="some levels of detail"):
        mixed = {"Event": {"Related": "related"}, "Other": "other"}
        ts.counts(
            REASONS, ["reason", "detail"], id="id", levels={"detail": mixed}
        )  # fmt: skip


def test_all_levels_below_one_row() -> None:
    data = REASONS[REASONS["reason"] != "Event"]
    said: Any = {"detail": {"Choice": {"Moved": "moved", "Rest": ["other", "tired"]}}}
    table = ts.counts(
        data, ["reason", "detail"], id="id", by="arm", levels=said, missing=False
    )
    assert names(table) == ["Choice", "Moved", "Rest", "Lost"]
    own = data[(data["arm"] == "A") & data["detail"].isin(["other", "tired"])]
    whole = int((data["arm"] == "A").sum())
    assert table.cell("Rest", "A") == f"{len(own)} ({100 * len(own) / whole:.1f})"
    assert not [x for x in table.notes if x.startswith("Not shown")]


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


def test_an_amount_beside_its_levels() -> None:
    """One column for each drug, and both have a bill of the first subject."""
    bills = pd.DataFrame({"id": [0, 0, 1, 2], "drug": list("XYXY")})
    bills["cost"] = [1, 2, 3, 4]
    table = TRIAL.summary(bills, "drug", sum_of="cost", across="levels")
    table = table.stats(categories="sum")
    assert [table.cell("drug", f"A | {x}") for x in "XY"] == ["1", "6"]
    assert [table.cell("drug", f"B | {x}") for x in "XY"] == ["3", "0"]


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
    (note,) = [x for x in table.notes if x.startswith("Each subject is counted at")]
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
    one = people.assign(arm=people["arm"].where(people["arm"] == "A"))
    own = ts.subject_data(one, id="id", by="arm").crosstab(
        shift, rows="region", columns="after"
    )
    size = int(((people["arm"] == "A") & (people["region"] == "S")).sum())
    assert f"S (N = {size})" in names(own)  # without those who have no arm
    grouped = TRIAL.crosstab(shift, rows="region", columns="after")
    assert "N" in names(grouped)  # one name for two arms has no single N


def test_the_subjects_can_spell_a_value_in_another_way() -> None:
    """The events say "N", the table of the subjects "North"."""
    long = {"N": "North", "S": "South", "W": "West"}
    people = PEOPLE.assign(region=PEOPLE["region"].map(long))
    trial = ts.subject_data(people, id="id", by="arm")
    table = trial.counts(FULL.drop(columns="arm"), ["region", "body"],
                         percent_of="region").stats("n/N")  # fmt: skip
    for short, name in long.items():
        size = int(((people["arm"] == "A") & (people["region"] == name)).sum())
        own = FULL[(FULL["region"] == short) & (FULL["arm"] == "A")]
        assert table.cell(short, "A") == f"{own['id'].nunique()}/{size}"


def test_a_condition_that_nobody_meets_keeps_its_100_percent() -> None:
    flags = {"Low": {"result": "low"}, "Trace": {"result": "trace"}}
    with pytest.warns(ts.SummaryWarning, match="never holds 'trace'"):
        table = TRIAL.counts(
            LABS, flags=flags, where={"test": "Glucose"}, percent_of="test"
        ).stats("n/N")
    size = LABS.merge(PEOPLE)[lambda x: x["test"] == "Glucose"]
    size = size.groupby("arm")["id"].nunique()
    assert table.cell("Trace", "A") == f"0/{size['A']}"


def test_the_other_levels_are_those_of_this_row() -> None:
    said: Any = {
        "detail": {
            "Event": {"Related": "related", "Else": "other"},
            "Choice": {"Moved": "moved", "Tired": "tired"},
        }
    }
    table = ts.counts(
        REASONS, ["reason", "detail"], id="id", levels=said, percent_of="detail",
        keep=lambda row: row.label in ("Related", "Moved"), others="Rest",
        missing=False,
    ).stats("n/N")  # fmt: skip
    for reason, detail in (("Event", "other"), ("Choice", "tired")):
        everybody = REASONS["detail"] == detail
        n = int((everybody & (REASONS["reason"] == reason)).sum())
        assert table.cell(f"{reason} > Rest", "All") == f"{n}/{int(everybody.sum())}"


def test_a_value_that_only_the_events_have_is_no_typing_mistake() -> None:
    people = pd.DataFrame({"id": range(6), "stage": ["Moderate", "Severe"] * 3})
    events = pd.DataFrame(
        {"id": [0, 1, 2], "stage": ["moderate", "severe", "moderate"]}
    )
    table = ts.subject_data(people, id="id").counts(
        events, "stage", percent_of="stage",
        levels={"stage": {"Mod": "moderate", "Sev": "severe"}},
    )  # fmt: skip
    table = table.stats("n/N")
    assert (table.cell("Mod", "All"), table.cell("Sev", "All")) == ("2/3", "1/3")


@pytest.mark.parametrize("base", ["group", "any event", "row", "visit"])
def test_a_row_above_does_not_change_the_percent_of_the_levels(base: str) -> None:
    """The same severities, with and without the row "Any" above them."""
    data = FULL.assign(visit=FULL["body"], grade=FULL["grade"].fillna("mild"))
    levels = {"grade": ["mild", "severe"]}
    options: Any = {"highest": "grade", "levels": levels, "within": "visit"}
    table = TRIAL.counts(
        data.drop(columns="arm"), "grade", percent_of=base,
        top_rows={"All": "overall", "Any": "any"}, **options,
    ).stats("n/N")  # fmt: skip
    worst = data.assign(high=data["grade"] == "severe")
    worst = worst.groupby(["visit", "arm", "id"], as_index=False)["high"].max()
    for visit, block in worst.groupby("visit"):
        for level, some in (
            ("mild", block[~block["high"]]),
            ("severe", block[block["high"]]),
        ):
            whole = {
                "group": int(N["A"]), "row": len(some),
            }.get(base, int((block["arm"] == "A").sum()))  # fmt: skip
            n = int((some["arm"] == "A").sum())
            assert table.cell(f"{visit} > Any > {level}", "A") == f"{n}/{whole}"
        any_event = int((block["arm"] == "A").sum())
        assert table.cell(f"{visit} > Any", "A") == f"{any_event}/{N['A']}"


def test_the_groups_of_each_severity_add_up_to_100() -> None:
    data = FULL.assign(grade=FULL["grade"].fillna("mild")).drop(columns="arm")
    table = TRIAL.counts(
        data, ["body", "grade"], highest="grade", percent_of="row",
        levels={"grade": ["mild", "severe"]},
    ).stats("{percent:.6f}")  # fmt: skip
    for body in ("Skin", "Head", "Eyes"):
        for level in ("mild", "severe"):
            both = [float(table.cell(f"{body} > {level}", arm)) for arm in ("A", "B")]
            assert sum(both) == pytest.approx(100, abs=1e-5)


def test_a_row_above_all_blocks_and_levels_in_columns_keep_the_group() -> None:
    data = FULL.assign(grade=FULL["grade"].fillna("mild")).drop(columns="arm")
    options: Any = {"highest": "grade", "levels": {"grade": ["mild", "severe"]}}
    severe = FULL[FULL["grade"] == "severe"]
    n = severe[severe["arm"] == "A"]["id"].nunique()
    want = f"{n}/{N['A']}"
    above = TRIAL.counts(
        data, "grade", within="body", percent_of="body",
        top_rows={"All": "overall"}, **options,
    ).stats("n/N")  # fmt: skip
    assert above.cell("All > severe", "A") == want  # it has no body of its own
    beside = TRIAL.counts(
        data, ["body", "grade"], across="levels", percent_of="row",
        top_rows={"Any": "any"}, **options,
    ).stats("n/N")  # fmt: skip
    assert beside.cell("Any", "A | severe") == want
    # Mild and severe stand in one row here, so the row is the class
    whole = FULL.groupby("body")["id"].nunique()
    for body in ("Skin", "Head", "Eyes"):
        assert beside.cell(body, "A | severe").endswith(f"/{whole[body]}")


# ---- total={"first column": "N"}: who is 100% in the row, as a column

GRADED = FULL.assign(grade=FULL["grade"].fillna("mild")).drop(columns="arm")
BESIDE: Any = {
    "highest": "grade", "across": "levels", "percent_of": "body",
    "levels": {"grade": ["mild", "severe"]},
}  # fmt: skip


@pytest.mark.parametrize("place", ["first column", "last column"])
def test_a_column_counts_who_is_100_percent_in_the_row(place: str) -> None:
    table = TRIAL.counts(GRADED, ["body", "grade"], total={place: "N"}, **BESIDE)
    heads = [str(c).split(" | ")[-1] for c in table.frame.columns if " | " in str(c)]
    levels = ["mild", "severe"]
    one = ["N", *levels] if place == "first column" else [*levels, "N"]
    assert heads == one * 2
    seen = 0
    for body in ("Skin", "Head", "Eyes"):
        for arm in ("A", "B"):
            own = FULL[(FULL["body"] == body) & (FULL["arm"] == arm)]
            n = own["id"].nunique()
            assert table.cell(body, f"{arm} | N") == str(n)
            # Each subject is in one of the two columns
            both = [table.cell(body, f"{arm} | {x}").split(" ")[0] for x in levels]
            assert sum(map(int, both)) == n
            seen += 1
    assert seen == 6


def test_the_column_of_subjects_stands_with_rows_for_the_groups_too() -> None:
    table = TRIAL.counts(
        GRADED, ["body", "grade"], total={"first column": "N"}, place="below", **BESIDE
    )
    own = FULL[(FULL["body"] == "Skin") & (FULL["arm"] == "A")]
    rows = table.frame.astype(str).to_numpy().tolist()
    skin = next(i for i, r in enumerate(rows) if r[0].strip() == "Skin")
    group_a = next(r for r in rows[skin:] if r[0].strip().startswith("A"))
    assert str(own["id"].nunique()) in group_a[1:3]


def test_a_total_of_subjects_and_a_total_group_go_together() -> None:
    both = ts.subject_data(PEOPLE, id="id", by="arm", total=True)
    table = both.counts(
        GRADED, ["body", "grade"], total={"first column": "N"}, **BESIDE
    )
    n = FULL[FULL["body"] == "Skin"]["id"].nunique()
    assert table.cell("Skin", "Total | N") == str(n)


@pytest.mark.parametrize(
    ("columns", "said", "options", "part"),
    [
        (["body", "grade"], {"left": "N"}, BESIDE, '"last column"'),
        (["body", "grade"], {"first column": "mild"}, BESIDE, "another name"),
        (["body"], {"first column": "N"}, {}, 'across="levels"'),
    ],
)
def test_a_column_that_cannot_stand_says_what_to_write(
    columns: list[str], said: dict[str, str], options: Any, part: str
) -> None:
    with pytest.raises(ts.InputError, match=part):
        TRIAL.counts(GRADED, columns, total=said, **options).frame  # noqa: B018


def test_the_note_on_100_percent_has_the_heading_of_the_block() -> None:
    table = TRIAL.counts(
        GRADED, {"grade": "Grade"}, within={"body": "Body system"}, percent_of="body"
    )
    said = "Percentages are based on subjects with the same Body system."
    assert said in table.notes
    every = TRIAL.counts(
        GRADED, {"grade": "Grade"}, within={"body": "Body system"},
        percent_of="any event",
    )  # fmt: skip
    assert any(n.endswith("in the data for the same Body system.") for n in every.notes)
