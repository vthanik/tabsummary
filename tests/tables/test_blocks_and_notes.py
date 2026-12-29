"""Blocks with empty cells, footnotes of single blocks, and summaries of events."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts
from tabular_summary import InputError

PEOPLE = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
SAFETY = ts.subject_data(PEOPLE, id="id", by="arm")


def lines(table: Any) -> list[str]:
    return [" ".join(line.split()) for line in str(table).splitlines()]


def notes(table: Any) -> str:
    return " ".join(table.notes)


# ---- a visit without a time point

VISITS = pd.DataFrame(
    {
        "id": [1, 2, 1, 2],
        "visit": ["Baseline", "Baseline", "Day 1", "Day 1"],
        "point": ["", "", "1 h", "1 h"],
        "value": [1.0, 2.0, 3.0, 4.0],
        "result": list("xyxy"),
    }
)


@pytest.mark.parametrize("empty", ["", None])
@pytest.mark.parametrize("kind", ["counts", "crosstab", "summary"])
def test_a_visit_without_a_time_point_keeps_its_rows(empty: Any, kind: str) -> None:
    data = VISITS.assign(point=VISITS["point"].replace("", empty))
    within = ["visit", "point"]
    out = {"id": "id", "out_of": pd.DataFrame({"id": [1, 2, 3]}), "within": within}
    if kind == "counts":
        table = ts.counts(data, "result", **out)
    elif kind == "crosstab":
        table = ts.crosstab(data.assign(end="z"), "result", "end", **out)
    else:
        table = ts.summary(data, "value", **out)
    printed = lines(table)
    at = printed.index("Baseline")
    assert printed[at + 1][:1] in "xn"  # no heading for a time point without a name
    assert "1 h" in printed[printed.index("Day 1") :]


# ---- footnotes name their block


def test_two_rows_of_one_name_in_the_note_on_missing_values() -> None:
    week = pd.DataFrame({"id": range(8), "x": [6, None, None, 7, 1, 1, 1, 1]})
    both = [week.assign(week=1), week.assign(week=2, x=[6.0] * 7 + [None])]
    flags = {f"Week {w}": {"week": w, "High": {"x": ">5"}} for w in (1, 2)}
    table = SAFETY.counts(pd.concat(both), flags=flags)
    assert "missing x: Week 1, High (2), Week 2, High (1)." in notes(table)


def test_a_limit_above_is_counted_only_in_its_own_row() -> None:
    events = pd.DataFrame(
        {"id": [1, 5, 3, 7], "x": [6, None, 7, None], "term": list("RRQQ")}
    )
    table = SAFETY.counts(events, flags={"High": {"x": ">5", "Rash": {"term": "R"}}})
    said = [note for note in table.notes if "missing x" in note]
    assert said == ["Percentages include 2 subjects with missing x."]


def test_none_or_all_names_the_block() -> None:
    rows = {"K": list("YNYNNNNN"), "Na": list("NNNNNNNN")}
    data = pd.concat(
        [pd.DataFrame({"id": range(8), "test": k, "new": v}) for k, v in rows.items()]
    )
    table = SAFETY.counts(
        data, flags={"Emergent": {"new": "Y"}}, within="test", percent_of="test"
    ).p_values("fisher")
    said = [n for n in table.notes if "none or all" in n]
    assert all(n.startswith("Na, Emergent: ") for n in said)
    joined = SAFETY.counts(
        data, flags={"Emergent": {"new": "Y"}}, within="test", percent_of="test"
    ).compare("A", "odds ratio (ci)")
    assert "Na, Emergent: in both groups, none or all" in notes(joined)


def test_a_level_without_a_place_in_the_order_is_not_said_to_have_one() -> None:
    events = pd.DataFrame(
        {"id": [1, 3, 0, 2, 5], "soc": list("SSSTT"), "pt": list("abbcc")}
    )
    order = {"pt": ["a", "b", "c"]}
    free = SAFETY.counts(events, ["soc", "pt"], sort="effect").compare("A")
    assert "Rows are ordered by the difference, largest first." in free.notes
    fixed = SAFETY.counts(events, ["soc", "pt"], sort="effect", levels=order)
    said = [n for n in fixed.compare("A").notes if "ordered" in n]
    assert said == ["soc: rows are ordered by the difference, largest first."]


def test_not_shown_uses_the_labels_of_the_blocks() -> None:
    events = pd.DataFrame({"id": [1, 3, 0], "soc": list("SST"), "pt": list("abc")})
    table = SAFETY.counts(
        events, "pt", within={"soc": "Class"}, keep=lambda r: r.percent["B"] > 30
    )
    assert "Class = S" in notes(table) and "soc =" not in notes(table)


def test_the_blocks_belong_to_the_percentages_of_a_crosstab() -> None:
    data = pd.DataFrame(
        {"id": [1, 2, 1, 2], "week": [1, 1, 2, 2], "r": list("xyxx"), "arm": "A"}
    )
    table = ts.crosstab(
        data, "arm", "r", within="week", id="id", percent_of="row",
        total={"first column": "n"},
    )  # fmt: skip
    assert "Percentages are based on subjects with the same week and arm." in (
        table.notes
    )
    assert "n, number of subjects in the row" in table.notes[-1]


# ---- what n and N count


def test_n_and_the_denominator_are_explained() -> None:
    known = pd.DataFrame({"id": range(1, 8), "up": list("YNYNNYN")})
    flags = {"Up": {"up": "Y"}}
    table = SAFETY.summary(known, flags=flags, across="stats")
    table = table.stats(categories=["N", "n", "%"])
    assert "Percentages are based on subjects with a non-missing value." in table.notes
    assert "n, number of subjects in the category" in table.notes[-1]
    assert "N, number of subjects in the denominator" in table.notes[-1]
    usual = SAFETY.summary(known, flags=flags)
    assert "N, number of subjects in the group" in usual.notes[-1]


@pytest.mark.parametrize("groups", ["columns", "rows"])
def test_n_of_a_mean_is_no_category(groups: Any) -> None:
    data = PEOPLE.assign(age=range(50, 58))
    table = ts.summary(data, "age", by="arm", across="stats")
    table = table.headings("column", groups=groups)
    assert "n, number of subjects with a value;" in table.notes[-1]


def test_an_empty_cell_with_a_name_is_no_known_value() -> None:
    people = PEOPLE.assign(sex=["F", "M", None, "M", "F", "F", "M", None])
    levels = {"sex": {"F": "F", "M": "M", "Not reported": None}}
    table = ts.summary(people, "sex", by="arm", known="n", levels=levels)
    assert (table.cell("n", "A"), table.cell("n", "B")) == ("3", "3")


# ---- other texts


def test_an_empty_name_of_a_flag_leaves_its_row_out() -> None:
    events = pd.DataFrame({"id": [1, 3], "term": ["Rash", "Rash"]})
    table = SAFETY.counts(events, flags={"": {"term": "Rash"}}).stats(["n", "%"])
    assert lines(table)[4:6] == ["n 0 2", "% 0 50.0"]


def test_a_whole_number_of_an_own_function_has_no_decimals() -> None:
    def size(x: Any) -> int:
        return len(x)

    data = PEOPLE.assign(x=[1.5, 2.5] * 4)
    table = ts.summary(data, "x", by="arm").stats([size])
    assert table.cell("Size", "A") == "4"


def test_a_text_for_empty_cells_also_prints_beside_other_values() -> None:
    data = pd.concat([PEOPLE.assign(hour=h, y=range(8), z=range(8)) for h in (1, 2)])
    data["z"] = data["z"].where(data["hour"] == 2)
    table = ts.over_time(
        data, ["y", "z"], id="id", by="arm", time="hour", across="values"
    )
    assert "N/A" in str(table.stats("mean", no_value="N/A"))
    assert "N/A" not in str(table.stats("mean"))


@pytest.mark.parametrize(
    ("call", "said"),
    [
        (
            lambda: SAFETY.summary(PEOPLE, "arm", across="levels").p_values(
                "chi-square"
            ),
            "no row of this table can have the 'chi-square' test",
        ),
        (
            lambda: SAFETY.summary("arm").stats(categories="{n} ({n:.0%})"),
            "n is a whole number and has no digits",
        ),
        (
            lambda: SAFETY.summary({"arm": {"First": "A"}}),
            r"levels=\{'arm': \{'First': 'A'\}\}",
        ),
    ],
)
def test_messages_that_help(call: Any, said: str) -> None:
    with pytest.raises(InputError, match=said):
        call()


# ---- several tables in one


@pytest.mark.parametrize("below", [True, False])
def test_a_part_with_the_name_of_its_only_block(below: bool) -> None:
    """As a column, "Baseline | Baseline" must not move the names beside it."""

    def part(visit: str) -> Any:
        data = PEOPLE.assign(visit=visit, g="x", c=list("xyxyxxyy"))
        more = {"by": "arm", "place": "below"} if below else {}
        return ts.crosstab(data, "g", "c", within="visit", **more)

    both = ts.combine({"Baseline": part("Baseline"), "After": part("Week 8")})
    names = ["Part", "Visit", *["Arm"] * below, "g"]
    printed = lines(both.headings("column", names=names))
    arm = "A (N = 4) " * below
    assert any(line.startswith(f"Baseline Baseline {arm}x") for line in printed)
    assert any(line.startswith(f"After Week 8 {arm}x") for line in printed)
    assert lines(both).count("Baseline") == 1  # in rows, one name is enough


def test_a_new_text_of_a_combined_table_is_explained() -> None:
    events = pd.DataFrame({"id": [1, 3], "term": ["Rash", "Rash"]})
    both = ts.combine({"One": SAFETY.counts(events, "term")})
    assert "n, number" not in both.notes[-1]
    changed = both.texts({"N = {n}": "N = {n}\nn (%)"})
    assert "n, number of subjects;" in changed.notes[-1]


# ---- unit=: all events of a subject

EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 3, 4, 4, 4],
        "days": [3, 12, 5, 1, 2, 9],
        "outcome": ["R", "R", "O", "R", "R", None],
    }
)


def test_a_summary_of_events() -> None:
    table = SAFETY.summary(
        EVENTS, ["days", "outcome"], unit="events", known=["outcome"]
    )
    printed = lines(table)
    assert printed[2] == "N = 4 N = 4"
    assert (table.cell("Mean (SD)", "A"), table.cell("Mean (SD)", "B")) == (
        "4.0 (4.36)", "6.7 (4.73)",
    )  # fmt: skip
    # Three events each, one of them without an outcome: the subjects would be 1 of 1
    assert (table.cell("R", "A"), table.cell("R", "B")) == ("2 (100)", "2 (66.7)")
    assert (table.cell("Missing", "A"), table.cell("Missing", "B")) == ("1", "0")
    assert "n = number of events." in table.notes
    assert "Percentages are based on events with a non-missing value." in table.notes
    assert "no row in the data" not in notes(table)
    whole = SAFETY.summary(EVENTS, "outcome", unit="events", percent_of="group")
    assert whole.cell("R", "A") == "2 (66.7)"
    beside = SAFETY.summary(EVENTS, "outcome", unit="events", missing_column=True)
    assert "outcome, n (%) 1" in lines(beside)


def test_events_of_one_subject_are_not_independent() -> None:
    table = SAFETY.summary(EVENTS, "days", unit="events")
    with pytest.raises(InputError, match="not independent"):
        table.p_values()
    said = "The CI treats the events of one subject as independent"
    assert said in notes(table.stats("mean (ci)")) and said not in notes(table)
    single = SAFETY.summary(EVENTS.drop_duplicates("id"), "days", unit="events")
    assert said not in notes(single.stats("mean (ci)"))


def test_unit_needs_the_subject() -> None:
    with pytest.raises(InputError, match="Name the column with the subject"):
        ts.summary(EVENTS, "days", unit="events")
    with pytest.raises(InputError, match="Leave unit= out"):
        SAFETY.summary(EVENTS, "outcome", sum_of="days", unit="events")
    with pytest.raises(InputError, match='write unit="events"'):
        SAFETY.summary(EVENTS, "days")
