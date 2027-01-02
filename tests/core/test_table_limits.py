"""``">3*ANRHI"``: a limit that stands in the data, against limits made in pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from table_data import only_page, stops

import tabsummary as ts

RNG = np.random.default_rng(21)
SIZE = 60
PEOPLE = pd.DataFrame(
    {
        "id": range(SIZE),
        "arm": RNG.choice(["A", "B"], SIZE),
        "base": RNG.choice([10.0, 20.0, 30.0, 60.0], SIZE),
        "high": RNG.choice([10.0, 20.0, np.nan], SIZE, p=[0.45, 0.45, 0.1]),
    }
)
LABS = pd.DataFrame(
    {
        "id": np.repeat(np.arange(SIZE), 3),
        "visit": ["Week 1", "Week 2", "Week 3"] * SIZE,
        "value": RNG.choice([5.0, 10.0, 20.0, 30.0, 40.0, 60.0, np.nan], 3 * SIZE),
        "limit": RNG.choice([10.0, 20.0, np.nan], 3 * SIZE, p=[0.45, 0.45, 0.1]),
        "low": RNG.choice([6.0, 12.0], 3 * SIZE),
    }
)
LABS["ratio"] = LABS.value / LABS.limit
ARMS = PEOPLE.groupby("arm").id.apply(set)


def study(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.subject_data(data, id="id", by="arm", **words)


def rows(table: Any) -> Any:
    return only_page(table).rows


def notes(table: Any, *words: str) -> list[str]:
    return [x for x in only_page(table).notes if all(one in x for one in words)]


def subjects(chosen: Any) -> list[str]:
    """The number of subjects with one of these records, for each arm."""
    return [str(len({*LABS[chosen].id} & own)) for own in ARMS]


@pytest.mark.parametrize(
    ("want", "chosen"),
    [
        (">3*limit", LABS.ratio > 3),
        (">=3*limit", LABS.ratio >= 3),
        ("<1*limit", LABS.ratio < 1),
        ("<= 0.5 * limit", LABS.ratio <= 0.5),
        (">1*limit, <=3*limit", (LABS.ratio > 1) & (LABS.ratio <= 3)),
        (">1*limit, <50", (LABS.ratio > 1) & (LABS.value < 50)),
        ([">3*limit", "<1*low"], (LABS.ratio > 3) | (LABS.value < LABS.low)),
        ([">3*limit", 5], (LABS.ratio > 3) | (LABS.value == 5)),
        ([">3*limit", None], (LABS.ratio > 3) | LABS.value.isna()),
        (">1e0*limit", LABS.ratio > 1),
    ],
)
def test_every_place_counts_the_same_as_pandas(want: Any, chosen: Any) -> None:
    table = study().table(LABS)
    assert rows(table.add_count(rows={"Here": {"value": want}}, stats="n")) == [
        ("Here", subjects(chosen))
    ]
    assert rows(table.add_count(rows="Here", where={"value": want}, stats="n")) == [
        ("Here", subjects(chosen))
    ]
    whole = study().table(LABS, where={"value": want})
    assert rows(whole.add_count(rows="Here", stats="n")) == [("Here", subjects(chosen))]
    classes = {"value": {"Here": want}}
    by = study().table(LABS, levels=classes, per_subject={"value": "each"})
    found = {k.strip(): v for k, v in rows(by.add_count("value", stats="n"))}
    assert found["Here"] == subjects(chosen)


def test_classes_of_one_visit() -> None:
    classes = {
        "Low": "<1*low",
        "Normal": ">=1*low, <=1*limit",
        "High": ">1*limit, <=3*limit",
        "More than 3 x ULN": ">3*limit",
    }
    table = study().table(LABS, where={"visit": "Week 2"}, levels={"value": classes})
    week = LABS.visit == "Week 2"
    value, low, limit = LABS.value, LABS.low, LABS.limit
    want = [
        subjects(week & (value < low)),
        subjects(week & (value >= low) & (value <= limit)),
        subjects(week & (value > limit) & (value <= 3 * limit)),
        subjects(week & (value > 3 * limit)),
    ]
    shown = dict(rows(table.add_count("value", stats="n")))
    assert [shown[name] for name in classes] == want


def test_the_worst_value_of_a_subject_in_its_class() -> None:
    data = LABS.dropna(subset=["value", "limit"])
    top = data[data.value == data.groupby("id").value.transform("max")]
    data = data[~data.id.isin(top.id[top.id.duplicated()])]  # each has one highest
    classes = {"High": ">1*limit", "Not high": "<=1*limit"}
    table = study().table(
        data, levels={"value": classes}, per_subject={"value": "highest"}
    )
    worst = data.loc[data.groupby("id").value.idxmax()]
    want = [
        [str(len({*worst[hit].id} & own)) for own in ARMS]
        for hit in (worst.value > worst.limit, worst.value <= worst.limit)
    ]
    shown = dict(rows(table.add_count("value", stats="n")))
    assert [shown["High"], shown["Not high"]] == want


def test_the_columns_of_the_subjects() -> None:
    chosen = PEOPLE.base > 2 * PEOPLE.high
    want = [str(int((chosen & (PEOPLE.arm == arm)).sum())) for arm in "AB"]
    one = study().table().add_count(rows={"High": {"base": ">2*high"}}, stats="n")
    assert rows(one) == [("High", want)]
    classes = {"base": {"High": ">2*high", "Normal": "<=2*high"}}
    by = study(levels=classes).table().add_count("base", stats="n")
    assert dict(rows(by))["High"] == want
    only = study(where={"base": ">2*high"})
    assert only.n == int(chosen.sum())
    beside = ts.table(PEOPLE, id="id", columns="base", levels=classes)
    page = only_page(beside.add_count("arm", stats="n"))
    assert [cells[0] for _, cells in page.rows] == want


def test_the_groups_of_the_subject_data_take_no_limit() -> None:
    classes = {"base": {"High": ">2*high", "Normal": "<=2*high"}}
    stops(
        lambda: ts.subject_data(PEOPLE, id="id", by="base", levels=classes),
        "takes its limit from high", "Calculate a variable",
    )  # fmt: skip


def test_a_highest_value_with_two_limits_stops() -> None:
    data = pd.DataFrame({"id": [1, 1, 2], "x": [50, 50, 9], "u": [10, 20, 10]})
    words: Any = {
        "levels": {"x": {"High": ">3*u", "Not high": "<=3*u"}},
        "per_subject": {"x": "highest"},
    }
    stops(
        lambda: ts.table(data, id="id", **words).add_count("x").pages,
        "Subject 1", "50", "different limits",
        r"the classes, the lowest first: per_subject=\{'x': \['High', 'Not high'\]\}",
    )  # fmt: skip
    data["u"] = [10, 15, 10]
    made = ts.table(data, id="id", **words).add_count("x", stats="n")
    assert rows(made)[-2:] == [("High", ["1"]), ("Not high", ["1"])]


def test_a_class_counts_the_same_beside_a_column_of_the_subjects() -> None:
    """The column stands in both files, and its limit too."""
    both = LABS.merge(PEOPLE[["id", "base", "high"]], on="id")
    classes = {"base": {"High": ">2*high", "Normal": "<=2*high"}}
    chosen = both.base > 2 * both.high
    table = study().table(both, levels=classes).add_count("base", stats="n")
    want = [str(both[chosen & both.id.isin(own)].id.nunique()) for own in ARMS]
    assert dict(rows(table))["High"] == want


def test_polars_counts_the_same() -> None:
    table = study(pl.from_pandas(PEOPLE)).table(
        pl.from_pandas(LABS, nan_to_null=True), where={"value": ">3*limit"}
    )
    assert rows(table.add_count(rows="Here", stats="n")) == [
        ("Here", subjects(LABS.ratio > 3))
    ]


def test_a_limit_of_decimals_is_met_by_the_same_number() -> None:
    data = pd.DataFrame({"id": [1, 2, 3], "x": [3.3, 3.31, 0.3], "u": [1.1, 1.1, 0.1]})
    assert 3 * 1.1 != 3.3
    table = ts.table(data, id="id")
    for want, count in ((">3*u", "1"), (">=3*u", "3"), ("<3*u", "0"), ("<=3*u", "2")):
        made = table.add_count(rows={"x": {"x": want}}, stats="n")
        assert rows(made) == [("x", [count])], want


def test_the_note_counts_the_records_without_a_limit() -> None:
    lost = int((LABS.value.notna() & LABS.limit.isna()).sum())
    text = f"value: {lost} records without limit are not counted"
    table = study().table(LABS)
    for made in (
        table.add_count(rows={"High": {"value": ">3*limit"}}),
        table.add_count(rows="High", where={"value": ">3*limit"}),
        study().table(LABS, where={"value": ">3*limit"}).add_count(rows="High"),
        study()
        .table(
            LABS, levels={"value": {"High": ">3*limit"}}, per_subject={"value": "each"}
        )
        .add_count("value"),
    ):
        assert notes(made, text), only_page(made).notes
    week = {"visit": "Week 2"}
    here = int(
        ((LABS.visit == "Week 2") & LABS.value.notna() & LABS.limit.isna()).sum()
    )
    made = (
        study().table(LABS, where=week).add_count(rows="x", where={"value": ">3*limit"})
    )
    assert notes(made, f"value: {here} records without limit")
    whole = table.add_count(rows="Low", where={"value": "<1*low"})
    assert not notes(whole, "without")


def test_the_subject_data_say_it_too() -> None:
    lost = int(PEOPLE.high.isna().sum())
    made = study(where={"base": ">2*high"}).table().add_count(rows="All")
    assert notes(made, f"base: {lost} subjects without high")


@pytest.mark.parametrize(
    ("want", "words"),
    [
        (">limit", ["write", '">1\\*limit"']),
        (">limit*3", ["write", '">3\\*limit"']),
        ("limit*3", ["write"]),
        (">3*limitt", ["no variable 'limitt'", "Did you mean 'limit'"]),
        ("!=3*limit", ["write"]),
        ("3*limit", ["write", '">=3\\*limit"']),
        ([">3*limit", "!=5"], ["the list"]),
        (">3*visit", ["visit must be numeric"]),
    ],
)
def test_other_forms_stop(want: Any, words: list[str]) -> None:
    table = study().table(LABS)
    stops(lambda: table.add_count(rows={"x": {"value": want}}).pages, *words)
    classes: Any = {
        "levels": {"value": {"x": want}}, "per_subject": {"value": "each"}
    }  # fmt: skip
    stops(lambda: study().table(LABS, **classes).add_count("value").pages, *words)


def test_the_limit_stands_in_the_same_data() -> None:
    table = study().table(LABS)
    stops(
        lambda: table.add_count(rows={"x": {"value": ">2*high"}}).pages,
        "high", "the same data",
    )  # fmt: skip


def test_at_risk_needs_an_answer_for_everybody() -> None:
    table = study().table(LABS)
    stops(
        lambda: table.add_count("visit", at_risk={"base": ">2*high"}).pages,
        "at_risk=", "high",
    )  # fmt: skip


def test_the_percentage_of_the_known_needs_the_limit_too() -> None:
    made = (
        study()
        .table(LABS)
        .add_count(
            rows={"High": {"value": ">3*limit"}}, stats="n/N", denominator="with_value"
        )
    )
    known = LABS.value.notna() & LABS.limit.notna()
    want = [
        f"{n}/{of}"
        for n, of in zip(subjects(LABS.ratio > 3), subjects(known), strict=True)
    ]
    assert rows(made) == [("High", want)]


def test_a_text_is_still_a_text() -> None:
    data = pd.DataFrame({"id": [1, 2], "x": [">3*u", "b"], "u": [1, 2]})
    made = ts.table(data, id="id").add_count(rows={"x": {"x": [">3*u"]}}, stats="n")
    assert rows(made) == [("x", ["1"])]


def test_figures_warn() -> None:
    lost = int((LABS.value.notna() & LABS.limit.isna()).sum())
    with pytest.warns(ts.SummaryWarning, match=f"{lost} rows without limit"):
        plot = study().plot.boxplot(
            LABS, "value", x="visit", where={"value": ">1*limit"}
        )
    assert int(plot.numbers["n"].sum()) == int((LABS.ratio > 1).sum())


CLASSES = {"Low": "<1*low", "Normal": ">=1*low, <=1*limit", "High": ">1*limit"}
WEEK = LABS[(LABS.visit == "Week 2") & (LABS.limit.notna() | LABS.value.isna())]
LONG = WEEK.assign(
    value=np.select(
        [WEEK.value < WEEK.low, WEEK.value <= WEEK.limit, WEEK.value > WEEK.limit],
        [*CLASSES],
        None,  # type: ignore[call-overload]
    )
)


@pytest.mark.parametrize(
    "step",
    [
        lambda t: t.add_count("value"),
        lambda t: t.add_count("value", denominator="with_value", stats="n/N (%)"),
        lambda t: t.add_count("value", stats="% (ci)").add_comparison(
            "p-value", "difference (ci)", reference="A"
        ),
        lambda t: t.add_count("value", sort="frequency"),
        lambda t: t.add_count("value", where={"value": "not missing"}),
        lambda t: t.add_count("low", "value").add_summary("limit"),
    ],
)
@pytest.mark.parametrize(
    "place", [{}, {"columns": "value"}, {"row_groups": "value"}, {"pages": "value"}]
)
def test_classes_work_like_a_column_made_in_pandas(step: Any, place: Any) -> None:
    if place and "value" in step.__code__.co_consts:
        step = lambda t: t.add_count("low").add_summary("limit", stats="mean (sd)")  # noqa: E731
    short = step(study().table(WEEK, levels={"value": CLASSES}, **place))
    long = step(study().table(LONG, levels={"value": [*CLASSES]}, **place))
    assert [page.rows for page in short.pages] == [page.rows for page in long.pages]
    assert [page.columns for page in short.pages] == [p.columns for p in long.pages]
    assert [page.notes for page in short.pages] == [page.notes for page in long.pages]


def test_the_note_on_two_limits_names_those_that_meet_neither() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5],
            "value": [1.0, 50.0, 50.0, 10.0, 10.0],
            "low": [5.0, None, 5.0, None, 5.0],
            "high": [None, 10.0, None, None, 10.0],
        }
    )
    # 1 is below low and 2 is above 3 * high, so both are known. 3 and 4 are not.
    want = {"value": ["<1*low", ">3*high"]}
    made = ts.table(data, id="id").add_count(rows={"Out": want}, stats="n")
    assert rows(made) == [("Out", ["2"])]
    assert notes(made, "value: 2 subjects without low or high are not counted.")


def test_a_column_of_text_takes_no_limit() -> None:
    data = pd.DataFrame({"id": [1, 2, 3], "x": ["3*u", "b", None], "u": 1, "v": 2})
    table = ts.table(data, id="id", levels={"x": ["3*u", "b", "3*v"]})
    assert rows(table.add_count("x", stats="n"))[:3] == [
        ("3*u", ["1"]), ("b", ["1"]), ("3*v", ["0"]),
    ]  # fmt: skip
    made = ts.table(data, id="id").add_count(rows={"y": {"x": "!=3*u"}}, stats="n")
    assert rows(made) == [("y", ["2"])]


def test_a_limit_with_a_comma_in_its_name_cannot_be_used() -> None:
    data = LABS.rename(columns={"limit": "high, u"})
    stops(
        lambda: study().table(data).add_count(rows={"x": {"value": ">3*high, u"}}),
        "'high, u' has a comma in its name", "Rename",
    )  # fmt: skip


WEEK_2 = {"visit": "Week 2"}


def _without(mask: Any) -> int:
    return int((mask & LABS.value.notna() & LABS.limit.isna()).sum())


@pytest.mark.parametrize("words", [{}, {"data": LABS}])
def test_the_note_on_classes_counts_the_records_of_the_step(words: Any) -> None:
    classes = {"Normal": "<=1*limit", "High": ">1*limit"}
    made = study().table(LABS, levels={"value": classes})
    here = _without(LABS.visit == "Week 2")
    assert 0 < here < _without(LABS.visit != "")
    shown = made.add_count("value", where=WEEK_2, **words)
    assert notes(shown, "without") == [
        f"value: {here} records without limit are not counted."
    ]


def test_the_note_on_other_values_counts_the_step_too() -> None:
    made = study().table(LABS, levels={"value": [5, 10, 20]})
    week = (LABS.visit == "Week 2") & LABS.value.isin([30, 40, 60])
    shown = made.add_count("value", where=WEEK_2)
    assert notes(shown, "Not shown") == [
        f"Not shown: {LABS[week].id.nunique()} subjects with another value of value "
        "(30, 40, 60)."
    ]


def test_notes_on_one_variable_name_their_rows() -> None:
    made = study().table(LABS)
    both = made.add_count(rows={
        "High": {"value": ">3*limit"}, "Above base": {"value": ">1*low"},
        "Either": {"value": [">3*limit", "<1*low"]},
    })  # fmt: skip
    low = LABS.value.notna() & LABS.limit.isna() & ~(LABS.value < LABS.low)
    assert notes(both, "without") == [
        f"High, value: {_without(LABS.visit != '')} records without limit are not "
        "counted.",
        f"Either, value: {int(low.sum())} records without limit or low are not "
        "counted.",
    ]
    made = study().table(LABS, levels={"value": {"High": ">1*limit"}})
    weeks = [f"Week {i}" for i in (1, 2)]
    for week in weeks:
        made = made.add_count("value", where={"visit": week}, label=f"In {week}")
    for start in ("not shown", "value"):
        assert len([x for x in notes(made) if f"In Week 1, {start}" in x]) == 1
        assert len([x for x in notes(made) if f"In Week 2, {start}" in x]) == 1


def test_100_percent_names_the_limit() -> None:
    known = {"denominator": "with_value"}
    table = study().table(LABS, where=WEEK_2)
    made = table.add_count(rows={"High": {"value": ">3*limit"}}, **known)
    assert notes(made, "Percentages: 100 % is the subjects with a value of value and ")
    assert notes(made, "and its limit.")
    made = table.add_count(rows={"High": {"value": ">30"}}, **known)
    assert notes(made, "is the subjects with a value of value.")
    table = study().table(LABS, where=WEEK_2, levels={"value": {"High": ">1*limit"}})
    made = table.add_count("value", **known)
    assert notes(made, "is the subjects with a value and its limit.")
