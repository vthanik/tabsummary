"""Where a number of the user stands in a figure with ``panels=``.

What no test here sees: a figure with a new way to split itself into panels. It must
set ``inside`` of its ``Source``, or split by one column, as ``panels=`` says.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
import test_every_figure as every

import tabsummary as ts
from tabsummary import InputError

SEX = {i: "F" if i % 3 == 0 or i % 7 == 0 else "M" for i in range(every.N)}


def with_sex(data: pd.DataFrame) -> pd.DataFrame:
    return data.assign(sex=data["id"].map(SEX))


PEOPLE, VISITS, LIVER = map(with_sex, (every.PEOPLE, every.VISITS, every.LIVER))
EVENTS = with_sex(every.EVENTS)
TRIAL = ts.subject_data(PEOPLE, id="id", by="arm")
ROWS = pd.DataFrame({"who": ["A", "B"] * 2, "sex": [*"FFMM"], "hr": [0.8, 1.1] * 2,
                     "lo": [0.6, 0.7] * 2, "hi": [1.1, 1.6] * 2})  # fmt: skip


def draw(name: str, *what: Any, **more: Any) -> Any:
    words = {"id": "id", "by": "arm", "panels": "sex", **more}
    data = words.pop("data", PEOPLE)
    return lambda **w: getattr(ts.plot, name)(data, *what, **words, **w)


TIME = {"time": "days", "event": {"end": 1}}
FIGURES = {
    "bars": draw("bars", "term", data=EVENTS, by=None, id=None, subject_data=TRIAL),
    "bland_altman": draw("bland_altman", "x", "y"),
    "boxplot": draw("boxplot", "y"),
    "concentration": draw("concentration", "y", x="week", data=VISITS),
    "cumulative_incidence": draw(
        "cumulative_incidence", **TIME, competing={"end": 2}
    ),
    "dose_response": draw("dose_response", "y", x="dose"),
    "ecdf": draw("ecdf", "x"),
    "hazard": draw("hazard", **TIME),
    "histogram": draw("histogram", "x", by=None),
    "hys_law": draw("hys_law", "value", data=LIVER, parameter="test", liver="ALT",
                    bilirubin="BILI", uln=20),
    "lines": draw("lines", "y", x="week", data=VISITS),
    "means": draw("means", "y", x="week", data=VISITS),
    "qq": draw("qq", "x"),
    "roc": draw("roc", "x", event={"ill": "yes"}),
    "scatter": draw("scatter", "x", "y"),
    "shift": draw("shift", "y", baseline="x", uln=35),
    "spider": draw("spider", "y", x="week", data=VISITS),
    "survival": draw("survival", **TIME),
    "swimmer": draw("swimmer", "days", data=PEOPLE.head(12), by=None),
    "volcano": draw("volcano", "term", data=EVENTS, by=None, id=None,
    subject_data=TRIAL,
                    reference="Arm A"),
    "waterfall": draw("waterfall", "change"),
}  # fmt: skip
NEW = pd.DataFrame({"at": [12.0, 14, 16, 18, 20], "y": [10.0, 12, 14, 16, 18],
                    "sex": [*"FFMMM"]})  # fmt: skip
PARTS = {"add_points": "points", "add_line": "lines", "add_bars": "bars"}


def at_axis(plot: Any, data: pd.DataFrame = NEW) -> pd.DataFrame:
    """The same rows with places that the x axis has."""
    axis = plot._spec.panels[0].x
    return data.assign(at=axis.names[0]) if axis.kind == "names" else data


def added(plot: Any, part: str = "points") -> dict[str, list[float]]:
    """By panel, the values that the user put in."""
    return {
        p.name: sorted(v for m in p.marks if m.key and m.part == part for v in
                       (m.y2 if part == "bars" else m.y))
        for p in plot._spec.panels
    }  # fmt: skip


def test_no_figure_with_panels_is_forgotten() -> None:
    """The others have no axes for values, or no column in ``panels=``."""
    have = {
        name for name in ts.plot.__all__
        if "panels" in getattr(getattr(ts.plot, name), "__annotations__", {})
    }  # fmt: skip
    assert have - {*FIGURES} == {"forest", "heatmap", "profile", "radar"}


@pytest.mark.parametrize("method", PARTS)
@pytest.mark.parametrize("name", FIGURES)
def test_rows_go_to_their_own_panel(name: str, method: str) -> None:
    plot = FIGURES[name]()
    rows = at_axis(plot)
    if method == "add_line" and rows["at"].nunique() == 1:
        rows = rows.drop_duplicates("sex")  # a line has one value at a place
    new = getattr(plot, method)(rows, x="at", y="y")
    assert added(new, PARTS[method]) == {
        sex: sorted(rows["y"][rows["sex"] == sex]) for sex in ("F", "M")
    }


@pytest.mark.parametrize("name", FIGURES)
def test_a_panel_with_a_name_of_the_user_gets_its_rows(name: str) -> None:
    plot = FIGURES[name](levels={"sex": {"Women": "F", "Men": "M"}})
    want = {"Women": [10.0, 12.0], "Men": [14.0, 16.0, 18.0]}
    assert added(plot.add_points(at_axis(plot), x="at", y="y")) == want
    shown = at_axis(plot, NEW.replace({"F": "Women", "M": "Men"}))
    assert added(plot.add_points(shown, x="at", y="y")) == want


@pytest.mark.parametrize("name", FIGURES)
def test_rows_without_the_column_stand_in_every_panel(name: str) -> None:
    plot = FIGURES[name]()
    rows = at_axis(plot).drop(columns="sex")
    everywhere = added(plot.add_points(rows, x="at", y="y"))
    assert everywhere == {"F": [*NEW["y"]], "M": [*NEW["y"]]}
    one = added(plot.add_points(rows, x="at", y="y", panel="M"))
    assert one == {"F": [], "M": [*NEW["y"]]}


def test_a_forest_plot() -> None:
    plot = ts.plot.forest(
        ROWS, label="who", estimate="hr", conf_low="lo", conf_high="hi", panels="sex"
    )
    rows = NEW.assign(at=[0.7, 0.8, 0.9, 1.0, 1.1], y=[0, 1, 0, 1, 1])
    assert [len(v) for v in added(plot.add_points(rows, x="at", y="y")).values()] == [
        2, 3,
    ]  # fmt: skip


def test_the_levels_of_the_subjects_name_the_panels_too() -> None:
    study = ts.subject_data(
        PEOPLE, id="id", by="arm", levels={"sex": {"Women": "F", "Men": "M"}}
    )
    plot = study.plot.scatter("x", "y", panels="sex").add_points(NEW, x="at", y="y")
    assert added(plot) == {"Women": [10.0, 12.0], "Men": [14.0, 16.0, 18.0]}


def test_classes_of_numbers_are_panels() -> None:
    plot = ts.plot.scatter(
        PEOPLE, "x", "y", panels="dose",
        levels={"dose": {"Low": "<=5", "High": ">5"}},
    )  # fmt: skip
    rows = NEW.assign(dose=[0, 5, 10, 20, 40])
    assert added(plot.add_points(rows, x="at", y="y")) == {
        "Low": [10.0, 12.0],
        "High": [14.0, 16.0, 18.0],
    }


def test_panels_by_group_and_by_a_column() -> None:
    plot = draw("histogram", "x")(total="All")
    both = NEW.assign(arm=["Arm A", "Arm B", "Arm A", "Arm B", "Arm B"])
    found = added(plot.add_points(both, x="at", y="y"))
    assert found["F, Arm A"] == [10] and found["M, Arm B"] == [16, 18]
    assert found["F, Arm C"] == [] and found["M, All"] == [14, 16, 18]
    found = added(plot.add_points(NEW, x="at", y="y"))
    assert found["F, Arm A"] == found["F, All"] == [10, 12]
    alone = ts.plot.histogram(PEOPLE, "x", by="arm", total="All")
    found = added(alone.add_points(both, x="at", y="y"))
    assert found["Arm A"] == [10, 14] and found["All"] == [*NEW["y"]]


def test_a_bar_chart_with_a_plot_for_each_group() -> None:
    plot = ts.plot.bars(EVENTS, "term", subject_data=TRIAL, panels="arm", total="All")
    rows = at_axis(plot, NEW.assign(arm=["Arm A", "Arm B"] * 2 + ["Arm B"]))
    found = added(plot.add_points(rows, x="at", y="y"))
    assert found["Arm A"] == [10, 14] and found["All"] == [*NEW["y"]]


def test_numbers_below_the_axis_know_the_name_of_their_panel() -> None:
    plot = FIGURES["means"](levels={"sex": {"Women": "F", "Men": "M"}})
    rows = pd.DataFrame({"week": [0, 0], "sex": ["F", "M"], "n": ["five", "six"]})
    below = plot.add_table(rows, text="n", x="week")._spec.below
    assert below.count("n", "Women", "", [0.0]) == ["five"]
    assert below.count("n", "Men", "", [0.0]) == ["six"]


def test_the_points_stay_in_their_panel_when_the_figure_is_drawn_anew() -> None:
    plot = FIGURES["survival"]().add_points(NEW, x="at", y="y")
    anew = plot.add_comparison("p-value", reference="Arm A")
    assert added(anew) == added(plot) == {"F": [10, 12], "M": [14, 16, 18]}


def test_rows_of_no_panel_are_an_error_or_a_note() -> None:
    plot = FIGURES["scatter"]()
    with pytest.raises(InputError, match="no row belongs to a panel") as error:
        plot.add_points(NEW.assign(sex="Girl"), x="at", y="y")
    assert "sex" in str(error.value) and "F, M" in str(error.value)
    with pytest.raises(InputError, match="no row belongs to the panel 'F'"):
        plot.add_points(NEW[2:], x="at", y="y", panel="F")
    some = plot.add_points(NEW.assign(sex=["F", None, "M", "X", "M"]), x="at", y="y")
    assert added(some) == {"F": [10.0], "M": [14.0, 18.0]}
    assert "Not shown: 2 added points that belong to no panel." in some.notes
    one = plot.add_points(NEW, x="at", y="y", panel="F")
    assert added(one) == {"F": [10.0, 12.0], "M": []}
    assert not any("no panel" in note for note in one.notes)


def test_an_empty_table_adds_nothing() -> None:
    plot = FIGURES["scatter"]()
    assert added(plot.add_points(NEW[:0], x="at", y="y")) == {"F": [], "M": []}


def test_yes_and_no_are_panels() -> None:
    data = PEOPLE.assign(old=PEOPLE["x"] > 25)
    plot = ts.plot.scatter(data, "x", "y", panels="old")
    rows = NEW.assign(old=np.array([True, False, False, False, True]))
    found = added(plot.add_points(rows, x="at", y="y"))
    assert found == {"Yes": [10.0, 18.0], "No": [12.0, 14.0, 16.0]}
