"""``subject_data``: said once, and every table follows."""

import re

import pandas as pd
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabsummary as ts
from tabsummary import InputError


def people(**words):
    return ts.subject_data(PEOPLE, **{"id": "id", "by": "arm", **words})


def test_the_print_says_who_is_counted():
    assert str(people()) == "8 subjects\nby arm: A (N = 4), B (N = 4)"
    assert str(people(by=None)) == "8 subjects"
    assert str(people(by=["arm", "sex"])).startswith(
        "8 subjects\nby arm and sex: A | F"
    )


def test_the_same_as_a_table_alone():
    alone = ts.summary(PEOPLE, ["age", "sex"], by="arm", total=True)
    assert str(people(total=True).summary(["age", "sex"])) == str(alone)


def test_a_condition_holds_for_all_tables_and_that_of_a_call_is_added():
    women = people(where={"sex": "F"})
    assert row(women.summary("age").stats("n"), "age, n") == ["2", "2"]
    old = women.summary("age", where={"age": ">=65"}).stats("n")
    assert row(old, "age, n") == ["1", "1"]  # women who are 65 or older
    assert [c.count for c in old._board.columns] == [1, 1]
    events = women.counts(EVENTS, "term", where={"grade": ">=2"})
    assert [c.count for c in events._board.columns] == [2, 2]  # everybody stays
    assert row(events, "Rash") == ["1 (50.0)", "1 (50.0)"]


def test_a_call_can_group_in_another_way():
    found = people().summary("age", by="sex", total=True, pool={"Both": ["F", "M"]})
    assert [c.key for c in found._board.columns] == ["F", "M", "Both", "Total"]
    assert [c.key for c in people().summary("age")._board.columns] == ["A", "B"]


def test_levels_are_joined_and_the_call_wins():
    base = people(levels={"sex": ["M", "F"], "grade": ["low", "high"]})
    found = base.summary(["sex", "grade"], levels={"sex": {"Women": "F", "Men": "M"}})
    assert labels(found) == ["sex, n (%)", "  Women", "  Men", "grade, n (%)", "  low",
                             "  high", "  Missing"]  # fmt: skip


def test_new_names_in_a_call_also_reach_the_columns_of_the_subjects():
    base = people(labels={"sex": "Sex"})
    subjects = PEOPLE.assign(days=[100.0] * 7 + [None])
    found = ts.subject_data(subjects, id="id", by="arm").counts(
        EVENTS, "term", time_at_risk="days", time_unit="days",
        labels={"days": "time on treatment"},
    )  # fmt: skip
    note = "Excluded from the rates: 1 subject with missing time on treatment."
    assert note in found.stats("event rate").notes
    base.counts(EVENTS, "term", labels={"sex": "Gender"})
    assert base.summary("sex").cell("Sex > F", "A")  # only that call changed


def test_a_column_of_the_subjects_is_no_line_of_another_table():
    say = r"sex is a column of the subjects.*within='sex'.*by='sex'"
    with pytest.raises(InputError, match=say):
        people().summary(EVENTS, "sex", id="id")
    with pytest.raises(InputError, match="there is no column 'trem'"):
        people().counts(EVENTS, "trem")


def test_another_denominator():
    more = pd.concat([PEOPLE, PEOPLE.assign(id=PEOPLE["id"] + 10)])
    found = people().counts(EVENTS, "term", out_of=more)
    assert row(found, "Rash") == ["1 (12.5)", "1 (12.5)"]


def test_the_table_can_come_first_or_not():
    assert row(people().summary(["sex"]), "F") == ["2 (50.0)", "2 (50.0)"]
    assert row(people().summary(PEOPLE, ["sex"]), "F") == ["2 (50.0)", "2 (50.0)"]
    assert row(people().summary(columns=["sex"]), "F") == ["2 (50.0)", "2 (50.0)"]
    assert "sex, n (%)" in labels(people().summary())


@pytest.mark.parametrize(
    ("call", "say"),
    [
        (lambda p: p.summary(PEOPLE, "age", "sex"), "a table and the columns, nothing"),
        (lambda p: p.summary("age", columns="sex"), "columns= is there twice"),
        (
            lambda p: p.summary("age", totl=True),
            "totl= is not known. Did you mean 'total'",
        ),
        (lambda p: p.summary("age", out_of=PEOPLE), "out_of= needs another table"),
        (lambda p: p.summary("age", id="id"), "id= needs another table"),
        (lambda p: p.summary("age", levels=["F"]), "levels=: write"),
        (lambda p: p.summary("agee"), "Did you mean 'age'"),
    ],
)
def test_wrong_calls_stop(call, say):
    with pytest.raises(InputError, match=say):
        call(people())


def test_a_later_change_of_the_users_table_does_not_reach_the_result():
    own = PEOPLE.copy()
    found = ts.subject_data(own, id="id", by="arm").summary("sex")
    before = str(found)
    own["sex"] = "F"
    assert str(found.stats(categories="n (%)")) == before


def test_steps_give_a_new_object():
    first = people()
    second = first.stats("mean")
    assert first is not second
    assert labels(first.summary("age"))[0] == "age"
    assert labels(second.summary("age"))[0] == "age, mean"


def test_planned_and_actual_treatment_give_other_tables() -> None:
    """The public CDISC pilot study as pharmaverseadam has it: 12 subjects were
    planned for the high dose and got the low dose. The counts are from its data."""
    high, low = "High Dose", "Low Dose"
    kinds = [
        # planned, actual, subjects, of them with pruritus
        ("Placebo", "Placebo", 86, 8),
        (low, low, 84, 21),
        (high, high, 72, 25),
        (high, low, 12, 0),
    ]
    people = pd.DataFrame(
        [
            {"TRT01P": planned, "TRT01A": actual, "itches": i < itch}
            for planned, actual, count, itch in kinds
            for i in range(count)
        ]
    ).assign(USUBJID=lambda d: range(len(d)))
    events = people[people["itches"]].assign(AEDECOD="PRURITUS")
    expected = {
        "TRT01A": (["86", "96", "72"], ["8 (9.3)", "21 (21.9)", "25 (34.7)"]),
        "TRT01P": (["86", "84", "84"], ["8 (9.3)", "21 (25.0)", "25 (29.8)"]),
    }
    for by, (subjects, cells) in expected.items():
        order = {by: ["Placebo", low, high]}
        safety = ts.subject_data(people, id="USUBJID", by=by, levels=order)
        table = safety.counts(events, {"AEDECOD": "Term"})
        assert row(table, "PRURITUS") == cells
        assert re.findall(r"N = (\d+)", str(table)) == subjects


CROSSED = pd.DataFrame({
    "id": [1, 1, 2, 2, 3, 3, 4, 4], "got": ["Drug", "Placebo"] * 4,
})  # fmt: skip
GOT = pd.DataFrame({
    "id": [1, 1, 2, 3], "got": ["Drug", "Placebo", "Drug", "Placebo"],
    "term": ["Headache"] * 4,
})  # fmt: skip


def test_each_subject_got_both_treatments():
    """``by=`` is a column of ``out_of=``, and the subjects do not have it."""
    crossed = ts.subject_data(CROSSED[["id"]].drop_duplicates(), id="id")
    table = crossed.counts(GOT, "term", by="got", out_of=CROSSED)
    want = ts.counts(GOT, "term", id="id", by="got", out_of=CROSSED)
    assert table.frame.equals(want.frame)
    assert table.cell("Headache", "Drug") == "2 (50.0)"


@pytest.mark.parametrize(
    ("events", "words", "hint"),
    [
        (GOT.rename(columns={"id": "who"}), {}, r'write it: id="\.\.\."'),
        (GOT, {"by": "got"}, "groups come from the table of the subjects"),
        (GOT, {"where": {"sex": "F"}}, "a column of the subjects"),
    ],
)
def test_two_tables_with_other_names(events, words, hint: str):
    people = pd.DataFrame({"id": [1, 2, 3], "sex": ["F", "M", "F"]})
    with pytest.raises(ts.InputError, match=hint):
        ts.subject_data(people, id="id").counts(events, "term", **words)


def test_a_group_that_only_the_other_table_has_is_added_to_the_subjects():
    """The way that the error names. Nobody without a row disappears in silence."""
    people = pd.DataFrame({"id": [1, 2, 3], "arm": ["P", "L", "H"]})
    labs = pd.DataFrame({"id": [1, 2], "group": ["Placebo", "Active"], "x": [1, 2]})
    alone = ts.subject_data(people, id="id", by="arm")
    with pytest.raises(ts.InputError, match="add 'group' to it, with one value"):
        alone.summary(labs, "x", by="group")

    added = people.merge(labs[["id", "group"]], how="left", validate="one_to_one")
    table = ts.subject_data(added, id="id", by="group").summary(labs, "x")
    assert [c.count for c in table._board.columns] == [1, 1]
    assert "Excluded: 1 subject with missing group." in str(table)


def test_a_subgroup_without_a_category_that_others_have_gives_no_warning(recwarn):
    data = pd.DataFrame(
        {"id": [1, 2, 3], "line": ["1", "1", "2"], "best": ["CR", "PR", "PR"]}
    )
    second = ts.subject_data(data, id="id").split_by("line")["2"]
    flags = {"Response": {"best": ["CR", "PR"]}}
    table = second.summary("best", flags=flags)
    assert row(table, "CR") == ["0"] and row(table, "Response, n (%)") == ["1 (100)"]
    second.summary(flags=flags, by="line")
    assert not recwarn.list

    with pytest.warns(ts.SummaryWarning, match="never holds 'none'"):
        second.summary(flags={"Response": {"best": ["none", "PR"]}})
