"""``label=`` takes the place of the name of a column, and makes no row of its own.

With one statistic the column has one row, and ``label=`` names it, cell for cell as
``labels=`` of the table does. The numbers are counted by hand from ``table_data.py``:

    Age     60 65 70 81 | 62 71 68 55 74            mean 69.0 | 66.0
    Weight  week 2:  60 64 80 82 | 61 70 66 90 88   mean 71.5 | 75.0
            week 10: 62 65 83    | 60 72 71 94      mean 70.0 | 74.25
"""

from collections.abc import Callable
from typing import Any

import pytest
from table_data import EVENTS, VISITS, content, labels, only_page, safety, stops

import tabsummary as ts

WEIGHT = VISITS[VISITS["param"] == "Weight"]
MEAN = "mean (sd)"
AGE = {"time": "age", "time_unit": "days", "event": {"sex": "F"}}


def visit(name: str) -> dict[str, Any]:
    return {"data": WEIGHT, "where": {"visit": name}}


SAME: dict[str, tuple[dict[str, Any], Callable[[Any, dict[str, Any]], Any]]] = {
    "alone": ({}, lambda t, said: t.add_summary("age", stats=MEAN, **said)),
    "its own words": (
        {}, lambda t, said: t.add_summary("age", stats="{mean:.1f}", **said)
    ),
    "the usual statistic": (
        {"summary_stats": "median"}, lambda t, said: t.add_summary("age", **said)
    ),
    "above counts": (
        {}, lambda t, said: t.add_summary("age", stats=MEAN, **said).add_count("sex")
    ),
    "below another": (
        {}, lambda t, said: t.add_summary("weight", stats=["n", "mean"])
        .add_summary("age", stats="mean", **said)
    ),
    "sections of the table": (
        {"row_groups": "sex"}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
    ),
    "sections of the step": (
        {}, lambda t, said: t.add_count("sex").add_summary(
            "value", data=WEIGHT, row_groups="visit", stats=MEAN, **said)
    ),
    "sections of the only step": (
        {}, lambda t, said: t.add_summary(
            "value", data=WEIGHT, row_groups="visit", stats=MEAN, **said)
    ),
    "pages": (
        {"pages": "sex"}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
    ),
    "subgroups": (
        {"subgroups": "sex"}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
    ),
    "stats_in_columns=True": (
        {"columns": "arm", "stats_in_columns": True},
        lambda t, said: t.add_summary("age", stats=["n", "mean"], **said),
    ),
    "stats_in_columns=True and sections": (
        {"columns": "arm", "stats_in_columns": True},
        lambda t, said: t.add_summary(
            "value", data=WEIGHT, row_groups="visit", stats=["n", "mean"], **said),
    ),
    "variables_in_columns=True": (
        {"columns": "arm", "variables_in_columns": True},
        lambda t, said: t.add_summary("age", stats=MEAN, **said)
        .add_summary("weight", stats=MEAN),
    ),
    "a comparison": (
        {}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
        .add_count("sex")
        .add_comparison("difference (ci)", "p-value", tests="t test",
        reference="Placebo")
    ),
    "adjusted means": (
        {}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
        .add_comparison(
            "adjusted mean", "difference (ci)", covariates="weight",
            reference="Placebo")
    ),
    "missing values": (
        {}, lambda t, said: t.add_summary("weight", stats=MEAN, **said).add_missing()
    ),
    "levels beside": (
        {"layout": "tabular"},
        lambda t, said: t.add_summary("age", stats=MEAN, **said).add_count("sex")
    ),
    "a theme": (
        {}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
        .add_count("sex").theme("journal")
    ),
    "precision": (
        {}, lambda t, said: t.add_summary("age", stats=MEAN, **said)
        .add_count("sex").precision(".3f", rows="Baseline")
    ),
    "several values of a subject": (
        {}, lambda t, said: t.add_count("sex").add_summary(
            "value", data=WEIGHT, per_subject={"value": "each"}, stats=MEAN, **said)
    ),
    "survival, one time": (
        {}, lambda t, said: t.add_survival(stats="median (ci)", **AGE, **said)
    ),
    "survival, one count": (
        {}, lambda t, said: t.add_survival(stats="events", **AGE, **said)
        .add_count("sex")
    ),
    "survival, its own sections": (
        {}, lambda t, said: t.add_count("race").add_survival(
            stats="median", row_groups="sex", **AGE, **said)
    ),
    "survival, stats_in_columns=True": (
        {"columns": "arm", "stats_in_columns": True},
        lambda t, said: t.add_survival(stats=["events", "median"], **AGE, **said),
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", SAME)
def test_it_is_the_same_as_labels_of_the_table(name: str) -> None:
    words, make = SAME[name]
    names = dict.fromkeys(["age", "value"], "Baseline")
    if name == "missing values":
        names = {"weight": "Baseline"}
    want = make(safety().table(**words, labels=names), {})
    made = make(safety().table(**words), {"label": "Baseline"})
    assert "Baseline" in str(want)
    assert content(made) == content(want)
    assert str(made) == str(want)


def test_one_row_and_no_line() -> None:
    table = safety().table().add_summary("age", stats="mean", label="Baseline")
    assert only_page(table).rows == [("Baseline", ["69.0", "66.0"])]
    page = only_page(table.add_count("sex"))
    assert page.rows[0] == ("Baseline, mean", ["69.0", "66.0"])


def test_one_column_at_two_visits() -> None:
    table = safety().table()
    for name in ("Week 2", "Week 10"):
        table = table.add_summary("value", stats="mean", label=name, **visit(name))
    assert only_page(table).rows == [
        ("Week 2", ["71.5", "75.0"]), ("Week 10", ["70.0", "74.3"]),
    ]  # fmt: skip
    beside = safety().table(columns="arm", stats_in_columns=True)
    for name in ("Week 2", "Week 10"):
        beside = beside.add_summary(
            "value", stats=["n", "mean"], label=name, **visit(name)
        )
    assert only_page(beside).rows == [
        ("Week 2", ["4", "71.5", "5", "75.0"]),
        ("Week 10", ["3", "70.0", "4", "74.3"]),
    ]


def test_explain_finds_the_row_by_this_text() -> None:
    table = safety().table().add_summary("age", stats="mean", label="Baseline")
    table = table.add_count("sex")
    assert "Baseline" in str(table.explain("Baseline, mean", "Placebo"))


# ---- a line of its own


def test_label_false_leaves_the_statistic_alone() -> None:
    table = safety().table().add_summary("age", stats=MEAN, label=False)
    assert labels(only_page(table)) == ["Mean (SD)"]
    page = only_page(table.add_count("sex"))
    assert page.rows[0] == ("Mean (SD)", ["69.0 (8.98)", "66.0 (7.58)"])


def test_a_line_above_one_row_is_a_block() -> None:
    table = safety().table()
    alone = table.add_summary("age", stats=MEAN, label=False)
    rows = [
        ("Baseline", ["", ""]), ("Mean (SD)", ["69.0 (8.98)", "66.0 (7.58)"]),
    ]  # fmt: skip
    assert only_page(ts.concat({"Baseline": alone})).rows == rows
    both = ts.concat({"Baseline": alone, "Who": table.add_count("sex")})
    assert only_page(both).rows[:2] == rows


# ---- what stays


def test_several_statistics_keep_their_line() -> None:
    table = safety().table()
    page = only_page(table.add_summary("age", label="Years", stats=["n", "mean"]))
    assert labels(page) == ["Years", "n", "Mean"]
    words = {"label": "Years", "stats": {"Average": "mean"}}
    assert labels(only_page(table.add_summary("age", **words))) == ["Years", "Average"]
    table = table.add_survival(label="Alive", stats=["events", "median"], **AGE)
    page = only_page(table)
    assert labels(page)[0].startswith("Alive")
    assert page.rows[0][1] == ["", ""]


@pytest.mark.parametrize("names", [None, {"age": "Baseline"}])
@pytest.mark.parametrize("place", ["step", "table", "subjects"])
def test_a_text_is_one_row_and_a_list_a_row_below(names: Any, place: str) -> None:
    """Also with one item, as ``.agg("mean")`` and ``.agg(["mean"])`` of pandas."""
    named = {} if names else {"label": "Baseline"}
    found = []
    for stats in ("mean", ["mean"]):
        said = {"summary_stats": stats}
        study = safety(**(said if place == "subjects" else {}))
        table = study.table(labels=names, **(said if place == "table" else {}))
        own = {"stats": stats} if place == "step" else {}
        found.append(only_page(table.add_summary("age", **own, **named)
                               .add_count("sex")).rows[:2])  # fmt: skip
    mean = ["69.0", "66.0"]
    assert found[0][0] == ("Baseline, mean", mean)
    assert found[1] == [("Baseline", ["", ""]), ("Mean", mean)]


def test_a_text_and_a_list_for_several_columns() -> None:
    table = safety().table(labels={"age": "Age", "weight": "Weight"})
    table = table.add_count("sex", stats="n")
    one = only_page(table.add_summary("age", "weight", stats="mean")).rows[3:]
    assert [text for text, _ in one] == ["Age, mean", "Weight, mean"]
    each = only_page(table.add_summary("age", "weight", stats=["mean"])).rows[3:]
    rows = [(text, cells) for text, cells in each if text]
    assert [text for text, _ in rows] == ["Age", "Mean", "Weight", "Mean"]
    assert [rows[1][1], rows[3][1]] == [cells for _, cells in one]


def test_events_keep_the_line_with_their_number() -> None:
    """Grades of the events of S01 to S04 (7) and of S05 to S09 (7)."""
    table = safety().table().add_summary(
        "grade", data=EVENTS, count_rows=True, stats="mean", label="Events"
    )  # fmt: skip
    page = only_page(table)
    assert page.rows[0] == ("Events", ["(N=7)", "(N=7)"])
    assert page.rows[1][1] == ["1.6", "1.7"]


# ---- what stops


def test_one_column_has_one_name_beside_the_others() -> None:
    table = safety().table(columns="arm", variables_in_columns=True)
    for name in ("Week 2", "Week 10"):
        table = table.add_summary("value", stats="mean", label=name, **visit(name))
    say = "value has one column and two names, 'Week 2' and 'Week 10'"
    stops(lambda: table, "variables_in_columns=True", say)


def test_no_row_and_no_column_without_a_name() -> None:
    for word in ("stats_in_columns", "variables_in_columns"):
        table = safety().table(**{word: True})
        stops(lambda t=table: t.add_summary("age", stats="mean", label=False),
              "label=False", "without a name")  # fmt: skip


def test_a_label_without_a_column_still_stops() -> None:
    stops(lambda: safety().table().add_count(label="Any"), "label=", "rows=")
