"""``per_page=`` of forest plots and bars: so many rows in one picture."""

import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary._errors import InputError

ROWS = pd.DataFrame({
    "part": [None, *["Sex"] * 2, *["Region"] * 5, *["Age"] * 3],
    "who": ["All", "F", "M", *"ABCDE", "<50", "50-65", ">65"],
    "hr": [0.8, 0.7, 0.9, 0.5, 1.2, 0.8, 0.9, 1.1, 0.7, 0.8, 2.4],
    "size": [100, 50, 50, *[20] * 5, 30, 30, 40],
    "p": [0.01, *[0.2] * 10],
}).assign(conf_low=lambda d: d["hr"] * 0.6,
conf_high=lambda d: d["hr"] * 1.6)  # fmt: skip
WORDS = {"label": "who", "row_groups": "part", "estimate": "hr", "conf_low": "conf_low",
         "conf_high": "conf_high", "weight": "size", "p_value": "p"}  # fmt: skip
SUBJECTS = pd.DataFrame({"id": range(90), "arm": ["A", "B", "C"] * 30})
TERMS = [f"Event {chr(65 + i)}" for i in range(7)]
EVENTS = pd.DataFrame(
    [{"id": i, "term": t} for i in range(90) for k, t in enumerate(TERMS)
     if i % (k + 2) == 0]
)  # fmt: skip


def names(plot):
    return [[*c.texts] for p in plot._pages() for c in p._spec.panels[0].columns[:1]]


def scales(plot, which="x"):
    return {
        (getattr(p, which).scale.low, getattr(p, which).scale.high)
        for one in plot._pages() for p in one._layout_of().plots
    }  # fmt: skip


def test_a_heading_goes_on_on_the_next_page():
    whole, plot = (ts.plot.forest(ROWS, **WORDS, **w) for w in ({}, {"per_page": 6}))
    assert names(plot) == [
        ["All", "Sex", "F", "M", "Region", "A"],
        ["Region", "B", "C", "D", "E"],
        ["Age", "<50", "50-65", ">65"],
    ]
    assert plot.numbers.equals(whole.numbers)
    assert plot.results.equals(whole.results)
    assert scales(plot) == scales(whole)
    assert [faults(p._layout_of()) for p in plot._pages()] == [[], [], []]


def test_the_symbols_mean_the_same_on_each_page():
    whole, plot = (ts.plot.forest(ROWS, **WORDS, **w) for w in ({}, {"per_page": 6}))
    sizes, again = (
        [m.own["markersize"] for p in one._pages() for m in p._spec.panels[0].marks
         if m.part == "points"] for one in (whole, plot)
    )  # fmt: skip
    assert sizes == again


def test_a_table_is_divided_too():
    people = SUBJECTS.assign(
        days=[30 + i * 7 % 200 for i in range(90)], dead=[i % 2 for i in range(90)],
        sex=["F", "M"] * 45, site=[f"Site {i // 3 % 4}" for i in range(90)],
    ).query("arm != 'C'")  # fmt: skip
    table = ts.subject_data(people, id="id", by="arm").table(subgroups=["sex", "site"])
    table = table.add_survival(time="days", time_unit="days", event={"dead": 1})
    table = table.add_comparison("hazard ratio (ci)", reference="A")
    whole, plot = (ts.plot.forest(table, **w) for w in ({}, {"per_page": 5}))
    assert len(plot._pages()) > 1
    assert plot.numbers.equals(whole.numbers)
    assert plot.results.equals(whole.results)
    assert scales(plot) == scales(whole)
    assert max(map(len, names(plot))) <= 5


def bars(**more):
    return ts.plot.bars(
        EVENTS, "term", id="id", by="arm", subject_data=SUBJECTS, **more
    )


@pytest.mark.parametrize("horizontal", [None, True, False])
def test_bars_are_divided_into_pages(horizontal):
    whole, plot = (bars(horizontal=horizontal, **w) for w in ({}, {"per_page": 3}))
    which, value = ("y", "x") if plot._spec.horizontal else ("x", "y")
    assert [getattr(p._spec.panels[0], which).names for p in plot._pages()] == [
        tuple(TERMS[i : i + 3]) for i in (0, 3, 6)
    ]
    for frame in ("numbers", "results"):
        key = ["name", "group", *(["statistic"] if frame == "results" else [])]
        one, two = (
            getattr(p, frame).sort_values(key, ignore_index=True) for p in (whole, plot)
        )
        pd.testing.assert_frame_equal(one, two)
    assert scales(plot, value) == scales(whole, value)
    assert [faults(p._layout_of()) for p in plot._pages()] == [[], [], []]


def test_each_page_of_bars_has_its_p_values():
    plot = bars(per_page=3).add_comparison("p-value", reference="A")
    whole = bars().add_comparison("p-value", reference="A")
    tests = [
        {(r["name"], r["group"]): r["text"] for r in p._spec.statistics
         if r["statistic"] == "p-value"} for one in (whole, plot) for p in one._pages()
    ]  # fmt: skip
    assert tests[0] == tests[1] | tests[2] | tests[3]
    for page in plot._pages():
        assert any("p-value" in t for t in texts(page._layout_of()))


@pytest.mark.parametrize("wrong", [0, 2.5, "6", True])
def test_what_is_no_number_of_rows(wrong):
    with pytest.raises(InputError, match="per_page=: write a number of rows, 30, not"):
        ts.plot.forest(ROWS, per_page=wrong, **WORDS)
    with pytest.raises(InputError, match="per_page=: write a number of categories"):
        bars(per_page=wrong)


def test_the_parts_of_one_bar_stay_together():
    grade = SUBJECTS.assign(grade=["x", "y", "z"] * 30)
    with pytest.raises(InputError, match="per_page=: with stack=True"):
        ts.plot.bars(grade, "grade", id="id", by="arm", stack=True, per_page=2)
