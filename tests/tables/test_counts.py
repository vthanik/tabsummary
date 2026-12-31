"""``ts.counts``: the usual tables of events, also against the pilot study's report.

The numbers of table 14-5.01 are typed from that report.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabreport as tr
from pilot import ARMS, pilot

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {"who": [1, 2, 3, 4, 5], "arm": list("AAABB"), "sex": list("MFMMF")}
)
EVENTS = pd.DataFrame(
    {
        "who": [1, 1, 2, 4, 4, 5, 5],
        "kind": ["Skin", "Skin", "Skin", "Skin", "Heart", "Heart", "Heart"],
        "term": ["Itch", "Itch", "Rash", "Itch", "Beat", "Beat", None],
        "grade": ["low", "high", "low", "low", "low", "high", "low"],
        "code": [9, 9, 9, 9, 1, 1, 1],
        "related": ["Y", "N", None, "N", "Y", "N", "N"],
        "week": [1, 2, 1, 1, 1, 2, 2],
    }
)
GRADES = {"grade": ["low", "high"]}


def count(what: Any = "term", data: Any = EVENTS, **options: Any) -> ts.Result:
    subjects = ts.subject_data(PEOPLE, id="who", by="arm")
    return subjects.counts(data, what, **options)


def rows(result: ts.Result) -> list[tuple[int, str, list[str]]]:
    board = result._board
    return [
        (r.indent, r.label, [r.cells.get(c.key, "") for c in board.columns])
        for r in board.rows
    ]


def test_a_subject_counts_once_in_each_line() -> None:
    result = count(["kind", "term"], top_rows={"Any": "any", "Events": "events"})
    assert rows(result.stats("n")) == [
        (0, "Any", ["2", "2"]),
        (0, "Events", ["3", "4"]),
        (0, "Skin", ["2", "1"]),
        (1, "Itch", ["1", "1"]),
        (1, "Rash", ["1", "0"]),
        (0, "Heart", ["0", "2"]),
        (1, "Beat", ["0", "2"]),
        (1, "Missing", ["0", "1"]),
    ]


def test_who_has_none() -> None:
    assert rows(count(top_rows={"None": "none"}).stats("n"))[0] == (
        0, "None", ["1", "0"],
    )  # fmt: skip


def test_one_line_for_each_question() -> None:
    flags = {"Any": {}, "High": {"grade": "high"}, "Related": {"related": ["Y", None]}}
    assert rows(count(None, flags=flags).stats("n")) == [
        (0, "Any", ["2", "2"]),
        (0, "High", ["1", "1"]),
        (0, "Related", ["2", "1"]),
    ]


def test_subjects_and_events_in_two_columns_and_in_one_cell() -> None:
    beside = count(across="stats", missing=False).stats(categories=["n (%)", "events"])
    assert rows(beside)[1] == (0, "Itch", ["1 (33.3)", "2", "1 (50.0)", "1"])
    one = count(missing=False).stats(categories="n (%) [events]")
    assert rows(one)[1] == (0, "Itch", ["1 (33.3) [2]", "1 (50.0) [1]"])


@pytest.mark.parametrize(
    ("least", "want"),
    [("40%", ["Beat", "Itch", "Missing"]), ("60%", ["Beat"]), (2, ["Beat"])],
)
def test_only_the_frequent_lines(least: Any, want: list[str]) -> None:
    assert [r[1] for r in rows(count(at_least=least))] == want


def test_a_column_of_several_groups_does_not_make_a_line_frequent() -> None:
    wide = {"total": True, "pool": {"Both": ["A", "B"]}}
    assert [r[1] for r in rows(count(at_least=2, **wide))] == ["Beat"]
    note = "Rows with at least 2 subjects in any group are shown."
    assert note in count(at_least=2, **wide).notes
    alone = ts.counts(EVENTS, "term", id="who", out_of=PEOPLE, at_least=2)
    assert [r[1] for r in rows(alone)] == ["Beat", "Itch"]


@pytest.mark.parametrize("cell", ["n (%)", "n (%) [events]", ["n/N", "% (ci)"]])
def test_stats_of_counts_need_no_word_before_them(cell: Any) -> None:
    result = count(missing=False)
    assert rows(result.stats(cell)) == rows(result.stats(categories=cell))
    people = ts.subject_data(PEOPLE.assign(end=list("FFMMF")), id="who", by="arm")
    table = people.crosstab(rows="sex", columns="end")
    assert rows(table.stats(cell)) == rows(table.stats(categories=cell))
    with pytest.raises(ts.InputError, match="is a cell for categories"):
        people.summary("sex").stats(cell)


def test_the_worst_grade_adds_up_to_the_line_above() -> None:
    result = count(["term", "grade"], highest="grade", levels=GRADES, missing=False)
    assert rows(result.stats("n"))[3:6] == [
        (0, "Itch", ["1", "1"]),
        (1, "low", ["0", "1"]),
        (1, "high", ["1", "0"]),
    ]
    least = count(["term", "grade"], lowest="grade", levels=GRADES, missing=False)
    assert rows(least.stats("n"))[4:6] == [
        (1, "low", ["1", "1"]),
        (1, "high", ["0", "0"]),
    ]


def test_the_grades_beside_each_other() -> None:
    result = count(
        ["term", "grade"], highest="grade", levels=GRADES, across="levels",
        missing=False,
    )  # fmt: skip
    assert [c.label for c in result._board.columns] == ["low", "high"] * 2
    assert rows(result.stats("n"))[1] == (0, "Itch", ["0", "1", "1", "0"])


def test_only_those_who_can_have_it_are_100_percent() -> None:
    result = count(at_risk={"Itch": {"sex": "M"}}).stats(categories="n/N (%)")
    assert result.cell("Itch", "A") == "1/2 (50.0)"
    assert result.cell("Rash", "A") == "1/3 (33.3)"


@pytest.mark.parametrize("name", ["Itch", "Itching"])
def test_who_can_have_a_line_with_a_new_name(name: str) -> None:
    levels = {"term": {"Itching": "Itch", "Others": ["Rash", "Beat"]}}
    result = count(at_risk={name: {"sex": "M"}}, levels=levels)
    assert result.stats(categories="n/N (%)").cell("Itching", "A") == "1/2 (50.0)"
    assert result.stats(categories="n/N").cell("Others", "A") == "1/3"
    assert (
        "Itching: percentages are based only on subjects with sex = M." in result.notes
    )


@pytest.mark.parametrize(
    ("names", "text"),
    [
        (["Rash"], "'Rash' stands in the line 'Others' together with other values"),
        (["Fever"], "there is no line 'Fever'"),
        (["Itch", "Itching"], "'Itch' and 'Itching' are the same line"),
    ],
)
def test_a_new_name_that_fits_no_line_stops(names: list[str], text: str) -> None:
    levels = {"term": {"Itching": "Itch", "Others": ["Rash", "Beat"]}}
    with pytest.raises(ts.InputError, match=re.escape(text)):
        count(at_risk={name: {"sex": "M"} for name in names}, levels=levels)


@pytest.mark.parametrize(
    ("base", "want"),
    [("group", "1/3 (33.3)"), ("any event", "1/2 (50.0)"), ("row", "1/2 (50.0)")],
)
def test_what_100_percent_is(base: str, want: str) -> None:
    assert count(percent_of=base).stats(categories="n/N (%)").cell("Itch", "A") == want


@pytest.mark.parametrize(
    ("sort", "want"),
    [
        (None, ["Skin", "Itch", "Rash", "Heart", "Beat"]),
        ("alphabet", ["Heart", "Beat", "Skin", "Itch", "Rash"]),
        ("B", ["Heart", "Beat", "Skin", "Itch", "Rash"]),
        ("events", ["Skin", "Itch", "Rash", "Heart", "Beat"]),
        ({"kind": "code", "term": "A"}, ["Heart", "Beat", "Skin", "Itch", "Rash"]),
        (["B", "events"], ["Heart", "Beat", "Skin", "Itch", "Rash"]),
    ],
)
def test_the_order_of_the_rows(sort: Any, want: list[str]) -> None:
    result = count(["kind", "term"], sort=sort, missing=False)
    assert [r[1] for r in rows(result)] == want


def test_terms_without_a_code() -> None:
    assert "Not coded" in [r[1] for r in rows(count(missing="Not coded"))]
    hidden = count(missing=False)
    assert "Missing" not in [r[1] for r in rows(hidden)]
    assert "term" in " ".join(hidden.notes)


def test_a_written_level_prints_although_nobody_has_it() -> None:
    result = count(levels={"term": ["Itch", "Cough"]}, missing=False).stats("n")
    assert rows(result) == [(0, "Itch", ["1", "1"]), (0, "Cough", ["0", "0"])]


def test_each_week_alone_and_two_headings() -> None:
    result = count(within="week", missing=False).stats("n")
    assert rows(result)[:3] == [
        (0, "1", ["", ""]),
        (1, "Itch", ["1", "1"]),
        (1, "Beat", ["0", "1"]),
    ]
    subjects = ts.subject_data(PEOPLE, id="who", by=["arm", "sex"])
    assert subjects.counts(EVENTS, "term").stats("n").cell("Itch", "A | M") == "1"


def test_nobody_has_an_event_and_polars() -> None:
    none = count(data=EVENTS.head(0))
    assert rows(none) == [(0, "Any event", ["0", "0"])]
    named = none.texts({"Any event": "Any death"})
    assert rows(named) == [(0, "Any death", ["0", "0"])]
    two = none.stats(categories=["n (%)", "events"])
    assert [r[2] for r in rows(two) if r[2] != ["", ""]] == [["0", "0"]] * 2
    subjects = ts.subject_data(pl.from_pandas(PEOPLE), id="who", by="arm")
    ours = subjects.counts(pl.from_pandas(EVENTS), ["kind", "term"])
    assert rows(ours) == rows(count(["kind", "term"]))


def test_the_notes_say_how_it_was_counted() -> None:
    result = count(
        percent_of="any event", at_risk={"Itch": {"sex": ["M", None]}}, at_least=1,
        missing=False,
    ).stats(categories="n (%) [events]")  # fmt: skip
    assert result.notes == (
        "Each subject is counted once in each row and can be in more than one row.",
        "Percentages are based on subjects with at least one record in the data.",
        "Itch: percentages are based only on subjects with sex = M or no value.",
        "Rows with at least 1 subject in any group are shown.",
        "term: missing in 1 subject.",
    )
    worst = count(
        ["term", "grade"], highest="grade", percent_of="row",
        levels=GRADES | {"term": ["Itch"]},
    ).stats(categories="n (ci)")  # fmt: skip
    assert worst.notes[:-1] == (
        "Each subject is counted at the highest grade.",
        "Percentages are based on all subjects in the row.",
        "Not shown: 3 subjects with another value of term (Beat, Rash).",
        "95% CI for percentages: Wilson.",
    )


@pytest.mark.parametrize(
    ("options", "text"),
    [
        ({"what": None}, "Name at least one column"),
        ({"top_rows": "any"}, 'top_rows=: write {"Any event": "any"'),
        ({"top_rows": {"Any": "all"}}, "top_rows"),
        ({"at_risk": "M"}, 'at_risk=: write {"Pregnancy"'),
        ({"at_risk": {"Itsch": {"sex": "M"}}}, "Did you mean 'Itch'"),
        ({"percent_of": "groups"}, "Did you mean 'group'"),
        ({"percent_of": "kind", "what": "grade"}, "has more than one kind"),
        ({"highest": "grade", "lowest": "grade"}, "not both"),
        ({"sort": {"terms": "events"}}, "Did you mean 'term'"),
        ({"at_least": "often"}, 'at_least=: write "5%"'),
        ({"across": "stat"}, "across"),
        ({"what": "trem"}, "Did you mean 'term'"),
    ],
)
def test_wrong_calls_say_what_to_write(options: Any, text: str) -> None:
    with pytest.raises(ts.InputError, match=re.escape(text)):
        count(**options)


def test_without_all_subjects_100_percent_is_not_known() -> None:
    with pytest.raises(ts.InputError, match="out_of=: give the table with all"):
        ts.counts(EVENTS, "term", id="who")


# ---- the CDISC pilot study


def safety() -> Any:
    return ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )


def test_adverse_events_as_in_the_report() -> None:
    result = safety().counts(
        pilot("adae"), ["AEBODSYS", "AEDECOD"], where={"TRTEMFL": "Y"},
        top_rows={"ANY BODY SYSTEM": "any"},
    ).stats(categories="n (%) [events]")  # fmt: skip
    for label, want in {
        "ANY BODY SYSTEM": ("65 (75.6) [281]", "77 (91.7) [412]", "76 (90.5) [433]"),
        "CARDIAC DISORDERS": ("12 (14.0) [26]", "13 (15.5) [30]", "15 (17.9) [30]"),
        "SINUS BRADYCARDIA": ("2 (2.3) [2]", "7 (8.3) [10]", "8 (9.5) [12]"),
        "ATRIAL FIBRILLATION": ("1 (1.2) [1]", "1 (1.2) [1]", "3 (3.6) [5]"),
    }.items():
        assert tuple(result.cell(label, arm) for arm in ARMS) == want


def test_percent_of_men_in_the_pilot_study() -> None:
    result = safety().counts(
        pilot("adae"), "AEDECOD",
        at_risk={"BENIGN PROSTATIC HYPERPLASIA": {"SEX": "M"}},
    ).stats(categories="n/N (%)")  # fmt: skip
    found = [result.cell("BENIGN PROSTATIC HYPERPLASIA", arm) for arm in ARMS]
    assert [x.split()[0] for x in found] == ["1/33", "0/34", "1/44"]


def test_a_note_says_only_what_a_reader_cannot_know():
    """How often a subject counts is no news, and so is what n and SD mean."""
    people = pd.DataFrame({"id": [1, 2], "arm": ["A", "B"]})
    events = pd.DataFrame({"id": [1, 1, 2], "term": ["Rash", "Rash", "Itch"]})
    study = ts.subject_data(people, id="id", by="arm")
    table = study.counts(events, {"term": "Term"})
    assert table.notes == ()
    assert table.stats(categories="n (%) [events]").notes == ()


def test_the_highest_level_is_named_only_if_a_subject_can_have_several():
    once = pd.DataFrame({"arm": ["A", "B"], "grade": [1, 2]})
    told = {"by": "arm", "highest": "grade", "levels": {"grade": [1, 2]}}
    assert not any("highest" in n for n in ts.counts(once, "grade", **told).notes)
    twice = once.assign(id=[1, 2])
    more = pd.concat([twice, twice.head(1).assign(grade=2)])
    note = "Each subject is counted at the highest grade."
    assert note in ts.counts(more, "grade", id="id", out_of=twice, **told).notes


# ---- what the cells show


def _head(table: ts.Result) -> list[str]:
    return [" ".join(x.split()) for x in str(table).splitlines()[1:4]]


@pytest.mark.parametrize(
    ("cell", "shown"),
    [("n (%) [events]", "n (%) [events]"), ("{n} [{events}]", "n [events]"),
     ("n/N (%)", "n/N (%)"), ("n", "n")],
)  # fmt: skip
def test_the_heading_names_what_is_not_n_and_percent(cell: str, shown: str) -> None:
    table = count({"term": "Term"}).stats(categories=cell)
    assert _head(table)[2].split(" ", 1) == ["Term", f"{shown} {shown}"]
    html = table.gt().as_raw_html().replace("\u00a0", " ").replace("&nbsp;", " ")
    assert shown in html
    assert shown not in str(table.texts({shown: ""})).split("Term")[0]
    for one in (
        table,
        table.texts({"N = {n}": "all {n}"}),
        table.texts({"N = {n}": ""}),
    ):
        page = str(tr.Report(one)._repr_html_()).replace("\u00a0", " ")
        assert page.count(shown) >= 2


def test_the_heading_stays_short_if_the_table_says_it_already() -> None:
    cell = "n (%) [events]"
    usual = count({"term": "Term"})
    assert usual._board.cell_text == "n (%)"
    named = count({"term": f"Term, {cell}"}).stats(categories=cell)
    rows = usual.stats(categories=["n (%)", "events"])
    for table in (named, rows):
        assert table._board.cell_text == ""


def test_the_heading_does_not_name_the_cells_if_the_rows_differ() -> None:
    events = count({"term": "Term"}).stats(categories="events")
    assert events._board.cell_text == "Events"
    term = next(r.label for r in events._board.rows)
    mixed = events.stats({"term": {term: "n (%)"}})
    assert any("(" in cell for cell in mixed._board.rows[0].cells.values())
    assert mixed._board.cell_text == ""


def test_tables_with_other_cells_below_each_other_name_them_in_a_note() -> None:
    events = count({"term": "Term"}).stats(categories="n (%) [events]")
    mixed = ts.combine({"All": count({"term": "Term"}), "Events": events})
    assert "Events: cells show n (%) [events]." in mixed.notes
    alike = ts.combine({"One": events, "Two": events})
    assert alike._board.cell_text == "n (%) [events]"
    assert not any("cells show" in note for note in alike.notes)


# ---- percent_of= with several columns


MEASURED = pd.DataFrame(
    {
        "who": [1, 2, 3, 4, 5, 1, 2, 4, 1, 3, 1, 5],
        "test": ["K"] * 8 + ["Na"] * 4,
        "week": [1, 1, 1, 1, 1, 2, 2, 2, 1, 1, 2, 2],
        "flag": list("HLLLHLHLHLLL"),
    }
)


def test_100_percent_is_the_same_test_and_the_same_week() -> None:
    def table(base: Any) -> ts.Result:
        return count("flag", MEASURED, within=["test", "week"], percent_of=base).stats(
            categories="n/N (%)"
        )

    both = table(["test", "week"])
    # K, week 1: subjects 1, 2 and 3 of group A; K, week 2: only 1 and 2
    shares = both.numbers.query("group == 'A' and statistic == 'N'")
    found = {(r["within"], r["level"]): int(r["value"]) for _, r in shares.iterrows()}
    assert found["test = K, week = 1", "L"] == 3
    assert found["test = K, week = 2", "L"] == 2
    assert found["test = Na, week = 1", "L"] == 2
    assert found["test = Na, week = 2", "L"] == 1
    said = "Percentages are based on subjects with the same test and week."
    assert said in both.gt().as_raw_html()
    # The other order of the names is the same question
    assert table(["week", "test"]).numbers.equals(both.numbers)


def test_100_percent_is_the_same_test_and_the_same_sex() -> None:
    where = {"test": "Na", "week": 1}
    table = count(
        "flag", MEASURED, where=where, within="sex", percent_of=["test", "sex"]
    ).stats(categories="n/N (%)")
    # Two men in group A (1 and 3) have this test; the woman (2) does not
    shares = table.numbers.query("group == 'A' and statistic == 'N'")
    assert {*shares[shares["within"] == "sex = M"]["value"]} == {2}
    one = count("flag", MEASURED, where=where, percent_of=["test"])
    assert one.frame.equals(
        count("flag", MEASURED, where=where, percent_of="test").frame
    )


def test_several_columns_for_100_percent_must_be_clear() -> None:
    with pytest.raises(ts.InputError, match="'H' has more than one week"):
        count("flag", MEASURED, within="test", percent_of=["test", "week"])
    with pytest.raises(ts.InputError, match="'tset' is not known"):
        count("flag", MEASURED, percent_of=["tset", "week"])
    with pytest.raises(ts.InputError, match="stands alone"):
        count("flag", MEASURED, percent_of=["group", "week"])
    with pytest.raises(ts.InputError, match="at least one column"):
        count("flag", MEASURED, percent_of=[])


def test_no_note_says_what_100_percent_is_if_a_row_shows_its_number() -> None:
    visits = pd.DataFrame(
        {"who": [1, 2, 3, 1, 2], "week": [1, 1, 1, 2, 2], "ill": list("YNYNY")}
    )
    seen = ts.subject_data(pd.DataFrame({"who": [1, 2, 3, 4]}), id="who")
    how: dict[str, Any] = {
        "within": "week",
        "percent_of": "week",
        "flags": {"Ill": {"ill": "Y"}},
    }
    bare = seen.counts(visits, **how)
    assert any("Percentages are based" in note for note in bare.notes)
    shown = seen.counts(visits, top_rows={"Seen": "n"}, **how)
    assert not any("Percentages are based" in note for note in shown.notes)
    # Here the row counts who was ill, and 100% is everybody of this age
    old = pd.DataFrame({"who": [1, 2, 3, 4], "age": ["old", "old", "new", "new"]})
    by_age = ts.subject_data(old, id="who").counts(
        visits[visits["ill"] == "Y"],
        within="age",
        percent_of="age",
        flags={"Ill": {"ill": "Y"}},
        top_rows={"Seen": "n"},
    )
    assert any("Percentages are based" in note for note in by_age.notes)
