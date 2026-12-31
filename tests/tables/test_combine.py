"""``ts.combine``: tables below each other and beside each other."""

from __future__ import annotations

import warnings
from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import LUNG, SEX, text

import tabsummary as ts

PATIENTS = LUNG.assign(good=(LUNG["ecog"] <= 1).map({True: "yes", False: "no"}))


def age(data: Any = PATIENTS, **more: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | more
    return ts.summary(data, "age", **said).stats("mean (sd)")


def good(data: Any = PATIENTS, **more: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | more
    return ts.summary(data, "good", **said)


def model(event: int = 1, **more: Any) -> ts.Result:
    return ts.model(
        PATIENTS, kind="logistic", event={"event": event}, predictors=["age", "sex"],
        levels=SEX, **more,
    )  # fmt: skip


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_below(engine: str) -> None:
    data = PATIENTS if engine == "pandas" else pl.from_pandas(PATIENTS)
    table = ts.combine({"At the start": age(data), "Well": good(data)})
    first, second = text(age()), text(good())
    assert text(table) == [
        ["At the start", "", ""], *[["  " + r[0], *r[1:]] for r in first],
        ["Well", "", ""], *[["  " + r[0], *r[1:]] for r in second],
    ]  # fmt: skip
    counts = [(c.label, c.count) for c in table._board.columns]
    assert counts == [("Men", 137), ("Women", 90)]
    assert type(table.numbers) is type(data)
    assert len(table.numbers) == len(age().numbers) + len(good().numbers)
    headings = {t.partition(": ")[0] for t in table.numbers["table"]}
    assert headings == {"At the start", "Well"}
    behind = table.rows_behind("yes", "Women")
    assert len(behind) == ((PATIENTS["sex"] == 2) & (PATIENTS["good"] == "yes")).sum()
    assert table.cell("Well > good, n (%) > yes", "Men") == good().cell("yes", "Men")
    assert type(table.gt()).__name__ == "GT"
    assert type(table.__tabreport__()).__name__ == "Report"


def test_another_n_has_its_own_row() -> None:
    old = PATIENTS[PATIENTS["age"] >= 65]
    table = ts.combine({"Everybody": age(), "65 or older": good(old)})
    assert [c.count for c in table._board.columns] == [None, None]
    n = [str((old["sex"] == s).sum()) for s in (1, 2)]
    assert text(table)[:2] == [["Everybody", "", ""], ["  N", "137", "90"]]
    assert text(table)[3:5] == [["65 or older", "", ""], ["  N", *n]]
    inside = ts.combine({"Study": table})
    women = old[(old["sex"] == 2) & (old["good"] == "yes")]
    assert len(inside.rows_behind("65 or older > good, n (%) > yes", "Women")) == len(
        women
    )


def test_steps_reach_every_table() -> None:
    table = ts.combine({"A": age(), "B": good()}).compare("Men").p_values()
    apart = {"A": age(), "B": good()}
    for heading, one in apart.items():
        whole = text(one.compare("Men").p_values())
        at = [r[0] for r in text(table)].index(heading) + 1
        own = [[r[0][2:], *r[1:]] for r in text(table)[at : at + len(whole)]]
        assert own == whole
    assert [c.role for c in table._board.columns] == ["group", "group", "effect", "p"]
    # What only one table says has its heading in front. What all say stands there once.
    notes = table.notes
    assert "A: Difference in means: t interval, unequal variances." in notes
    twice = ts.combine({"A": age(), "B": age()}).compare("Men")
    assert twice.notes == age().compare("Men").notes


def test_a_dictionary_goes_where_the_column_is() -> None:
    table = ts.combine({"A": age(), "B": good()})
    assert (
        table.precision({"age": ".3f"})
        .cell("A > age, mean (SD)", "Men")
        .startswith(age().precision({"age": ".3f"}).cell("age, mean (SD)", "Men"))
    )
    tested = table.p_values({"age": "wilcoxon"})
    rows = {r[0].strip(): r[-1] for r in text(tested)}
    assert rows["age, mean (SD)"]
    assert not rows["good, n (%)"]
    with pytest.raises(ts.InputError, match=r"no table has a column 'agee'.*'age'"):
        table.precision({"agee": ".1f"})


def test_a_step_that_fits_one_table_is_quiet() -> None:
    table = ts.combine({"A": age(), "B": good()})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert table.precision(".3f").cell("yes", "Men") == good().cell("yes", "Men")
    both = ts.combine({"A": good(), "B": good()})
    with pytest.warns(ts.SummaryWarning, match="changes nothing"):
        both.precision(".3f")


def test_beside() -> None:
    more = age(by=None).stats(["mean (sd)", "median"])
    table = ts.combine(
        {"By sex": age().stats(["n", "median"]), "All": more}, beside=True
    )
    assert [(*c.spanners, c.label) for c in table._board.columns] == [
        ("By sex", "Men"), ("By sex", "Women"), ("All",)
    ]  # fmt: skip
    names = [r[0].strip() for r in text(table)]
    assert names == ["age", "Mean (SD)", "n", "Median"]
    cells = {r[0].strip(): r[1:] for r in text(table)}
    assert cells["n"] == ["137", "90", ""]
    assert cells["Mean (SD)"][:2] == ["", ""]
    assert all(cells["Median"])
    with pytest.raises(ts.InputError, match="'B' has no row in common"):
        ts.combine({"A": age(), "B": good()}, beside=True)


def test_two_models() -> None:
    parts = {"Dead": model(), "Alive": model(0)}
    beside = ts.combine(parts, beside=True)
    one, two = text(model()), text(model(0))
    assert text(beside) == [[*a, *b[1:]] for a, b in zip(one, two, strict=True)]
    below = ts.combine(parts)
    assert len(below._board.columns) == len(model()._board.columns)
    assert "Dead: odds ratios" in below.tables
    pd.testing.assert_frame_equal(
        below.tables["Alive: odds ratios"], model(0).tables["odds ratios"]
    )
    inside = ts.combine({"Both": beside, "Again": beside})
    assert [r[0] for r in text(inside)][:2] == ["Both", "  age"]
    assert len(inside.rows_behind("Both > sex > Women", "Dead | n")) == 90


def test_two_rows_with_one_name() -> None:
    data = PATIENTS.assign(other=PATIENTS["good"])
    twice = ts.summary(data, {"good": "Well", "other": "Well"})
    table = ts.combine({"A": twice, "B": twice}, beside=True)
    assert [r[1] for r in text(table)] == [r[1] for r in text(twice)]
    assert [r[2] for r in text(table)] == [r[1] for r in text(twice)]


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: ts.combine(age()), "write your heading first"),  # type: ignore[arg-type]
        (lambda: ts.combine({}), "write your heading first"),
        (lambda: ts.combine({1: age()}), "must be a text"),  # type: ignore[dict-item]
        (lambda: ts.combine({"A": age().gt()}), "'A' is no table .*Combine first"),
        (
            lambda: ts.combine({"A": age(), "B": age(by="part", levels=None)}),
            "different groups. A: Men, Women; B: a, b, c",
        ),
        (
            lambda: ts.combine({"A": age(), "B": age(by=None)}, beside=True).compare(
                "Men"
            ),
            "B: .*before ts.combine",
        ),
        (lambda: ts.combine({"A": age()}).subgroups("part"), "behind one table"),
        (lambda: ts.combine({"A": age()}).plot(), "draw one table"),
    ],
)
def test_messages(call: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        call()


def test_the_n_of_finished_numbers() -> None:
    data = pd.DataFrame(
        {"row": ["a"] * 4, "arm": ["Drug"] * 2 + ["Placebo"] * 2,
         "visit": ["W1", "W2"] * 2, "x": [1.5, 2.5, 3.5, 4.5]}
    )  # fmt: skip

    def table(**people: int) -> ts.Result:
        return ts.from_numbers(
            data, rows="row", columns=["arm", "visit"], group_n=people or None
        )

    other = ts.combine({"All": table(Drug=98), "Part": table(Drug=50)})
    assert text(other) == [
        ["All", "", "", "", ""], ["  N", "98", "98", "", ""],
        ["  a", "1.5", "2.5", "3.5", "4.5"],
        ["Part", "", "", "", ""], ["  N", "50", "50", "", ""],
        ["  a", "1.5", "2.5", "3.5", "4.5"],
    ]  # fmt: skip
    three = {"rows": "row", "columns": ["arm", "visit", "test"]}
    deep = [
        ts.from_numbers(data.assign(test="K"), group_n={"Drug": n}, **three)
        for n in (98, 50)
    ]
    assert text(ts.combine({"All": deep[0], "Part": deep[1]})) == text(other)
    third = ts.combine({"a": table(Drug=98), "b": table(Drug=50), "c": table()})
    assert text(third)[7] == ["  N", "", "", "", ""]
    # the same N, or an N in one of them only, stands in the heading
    for parts in ([table(Drug=98)] * 2, [table(), table(Drug=98)]):
        same = ts.combine(dict(zip("ab", parts, strict=True)))
        assert [c.spanners for c in same._board.columns] == [("Drug\nN = 98",)] * 2 + [
            ("Placebo",)
        ] * 2
        assert len(text(same)) == 4


def finished(groups: list[str], **more: Any) -> ts.Result:
    data = pd.DataFrame({"row": "x", "arm": groups, "v": [*range(1, len(groups) + 1)]})
    return ts.from_numbers(data, rows="row", columns="arm", **more)


def test_finished_numbers_stand_below_a_table_with_the_same_groups() -> None:
    first = text(age())
    for groups, cells in ((["Men", "Women"], ["1", "2"]), (["Women"], ["", "1"])):
        table = ts.combine({"Age": age(), "Done": finished(groups)})
        assert text(table) == [
            ["Age", "", ""], *[["  " + r[0], *r[1:]] for r in first],
            ["Done", "", ""], ["  x", *cells],
        ]  # fmt: skip
    turned = ts.combine({"Done": finished(["Men", "Women"]), "Age": age()})
    assert [(c.label, c.count) for c in turned._board.columns] == [
        ("Men", 137), ("Women", 90),
    ]  # fmt: skip
    # another N gets a row of its own, as for all tables
    other = finished(["Men", "Women"], group_n={"Men": 99})
    found = text(ts.combine({"Age": age(), "Done": other}))
    assert [r[1:] for r in found if r[0] == "  N"] == [["137", "90"], ["99", ""]]
    # no heading in common: the message names the headings of both
    wanted = "different groups. A: Men, Women; B: men, women. "
    for parts in ([age(), finished(["men", "women"])],):
        with pytest.raises(ts.InputError, match=wanted):
            ts.combine(dict(zip("AB", parts, strict=True)))
    # each table counts, also behind two finished ones
    three = {"a": finished(["men"]), "b": finished(["Men"]), "c": age()}
    with pytest.raises(
        ts.InputError, match=r"different groups\. c: Men, Women; a: men"
    ):
        ts.combine(three)


VISITS = pd.DataFrame(
    [(1, "x", "low", 1.0), (1, "x", "high", 2.0), (1, "y", "low", 3.0),
     (2, "x", "low", 4.0), (3, "y", "high", 5.0), (4, "x", "high", 6.0)],
    columns=["id", "term", "grade", "v"],
)  # fmt: skip
ARMS = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": ["A", "A", "B", "B", "B"]})
WITH_ARM = VISITS.drop_duplicates(["id", "term"]).merge(ARMS, on="id")


def spread(kind: str, by: str | None, term: list[str] | None = None) -> ts.Result:
    """A table with statistics or levels beside each other."""
    events: Any = {"id": "id", "out_of": ARMS, "by": by}
    said = {"levels": {"term": term}} if term else {}
    if kind == "levels":
        return ts.counts(VISITS, ["term", "grade"], across="levels", **events, **said)
    if kind == "stats":
        return ts.counts(VISITS, "term", across="stats", **events, **said).stats(
            ["n", "events"]
        )
    return ts.over_time(
        WITH_ARM, "v", time="term", id="id", by=by, across="stats", **said
    ).stats(["n", "mean"])


@pytest.mark.parametrize("by", [None, "arm"])
@pytest.mark.parametrize("kind", ["levels", "stats", "time"])
def test_tables_with_columns_inside_the_groups(kind: str, by: str | None) -> None:
    one = spread(kind, by)
    below = ts.combine({"One": one, "Two": spread(kind, by, ["y"])})
    alone = text(one)
    assert text(below)[1 : len(alone) + 1] == [["  " + r[0], *r[1:]] for r in alone]
    beside = ts.combine({"One": one, "Two": spread(kind, by)}, beside=True)
    assert text(beside) == [[*r, *r[1:]] for r in alone]
    # The rows behind a cell are those of the part, for a group and not a statistic
    row, group = one._board.rows[-1].label, "B" if by else None
    wanted = one.rows_behind(row, group)
    assert len(wanted) > 0
    pd.testing.assert_frame_equal(below.rows_behind(f"One > {row}", group), wanted)
    side = f"Two | {group or 'All'}"
    pd.testing.assert_frame_equal(beside.rows_behind(row, side), wanted)
    # and a table of such tables
    both = ts.combine({"All of it": below, "Again": below})
    found = both.rows_behind(f"Again > One > {row}", group)
    pd.testing.assert_frame_equal(found, wanted)


def test_an_empty_heading_gives_no_line() -> None:
    table = ts.combine({"": age(), "Well": good()})
    first, second = text(age()), text(good())
    assert text(table) == [
        *first, ["Well", "", ""], *[["  " + r[0], *r[1:]] for r in second]
    ]  # fmt: skip
    name = age()._board.rows[0].label
    assert table.cell(name, "Men") == age().cell(name, "Men")
    wanted = age().rows_behind(name, "Men")
    pd.testing.assert_frame_equal(table.rows_behind(name, "Men"), wanted)
    # also as the last one, and a step reaches it
    turned = ts.combine({"Well": good(), "": age()}).stats("median")
    assert text(turned)[-1] == text(age().stats("median"))[-1]
    # its notes and numbers stand without a sign in front
    dropped = age(PATIENTS.assign(sex=PATIENTS["sex"].mask(PATIENTS["age"] > 80)))
    for note in dropped.notes:
        assert note in ts.combine({"": dropped, "Well": good()}).notes
    tables = {n["table"] for n in table._board.numbers}
    assert tables == {"summary", "Well: summary"}


def test_an_empty_heading_with_other_people_has_its_own_n() -> None:
    fewer = age(PATIENTS[PATIENTS["age"] < 60])
    table = ts.combine({"": age(), "Younger": fewer})
    found = [r for r in text(table) if r[0].strip() == "N"]
    young = PATIENTS[PATIENTS["age"] < 60]["sex"].value_counts()
    assert found == [["N", "137", "90"], ["  N", *(str(young[s]) for s in (1, 2))]]


def test_where_an_empty_heading_does_not_work() -> None:
    with pytest.raises(ts.InputError, match=r"beside=True.*needs a heading"):
        ts.combine({"": age(), "Well": age()}, beside=True)
    with pytest.raises(ts.InputError, match="must be a text"):
        ts.combine({" ": age(), "Well": good()})
    other = ts.summary(PATIENTS, "age", by="good")
    with pytest.raises(ts.InputError, match=r"the table without a heading: Men, Women"):
        ts.combine({"": age(), "Well": other})
    with pytest.raises(ts.InputError, match=r"^\.stats"):
        ts.combine({"": age(), "Well": good()}).stats("nothing")


def test_tables_without_groups_beside_each_other_have_no_line_all() -> None:
    def alone(column: str, **more: Any) -> ts.Result:
        return ts.summary(PATIENTS, {column: "Value"}, **more).stats("mean")

    def heads(table: ts.Result) -> list[tuple[str, tuple[str, ...], int | None]]:
        return [(c.label, c.spanners, c.count) for c in table._board.columns]

    parts = {"Age": alone("age"), "Days": alone("time")}
    table = ts.combine(parts, beside=True)
    assert heads(table) == [("Age", (), 227), ("Days", (), 227)]
    mean = f"{PATIENTS['age'].mean():.1f}"
    assert table.cell("Value, mean", "Age | All") == mean
    # beside a table with groups, and one step further in
    by = alone("age", by="sex", levels=SEX)
    mixed = ts.combine({"All patients": alone("age"), "By sex": by}, beside=True)
    assert heads(mixed) == [
        ("All patients", (), 227), ("Men", ("By sex",), 137), ("Women", ("By sex",), 90)
    ]  # fmt: skip
    twice = ts.combine({"First": table, "Second": table}, beside=True)
    assert heads(twice)[0] == ("Age", ("First",), 227)
    # an own word for the column stays, and so does a total beside groups
    own = {k: v.texts({"All": "Everybody"}) for k, v in parts.items()}
    assert heads(ts.combine(own, beside=True))[0] == ("Everybody", ("Age",), 227)
    total = alone("age", by="sex", total="All")
    both = ts.combine({"a": total, "b": total}, beside=True)
    assert ("All", ("a",), 227) in heads(both)


def test_a_note_without_its_words_goes_with_the_name_in_front() -> None:
    years = ts.summary(PATIENTS, flags={"All": {}}, sum_of="age", by="sex", levels=SEX)
    table = ts.combine({"Age": age(), "Status": years})
    those = [note for note in table.notes if note.startswith("Status: ")]
    assert those
    less = table.texts({note.removeprefix("Status: "): "" for note in those})
    assert [*less.notes] == [n for n in table.notes if n not in those]


def test_no_p_value_for_a_column_that_is_alone_in_its_table() -> None:
    table = ts.combine({"A": age(), "B": good()}).p_values({"age": False})
    rows = {r[0].strip(): r[-1] for r in text(table)}
    assert not rows["age, mean (SD)"]
    assert rows["good, n (%)"]
    none = ts.combine({"A": age(), "B": good()})
    assert str(none.p_values({"age": False, "good": False})) == str(none)
