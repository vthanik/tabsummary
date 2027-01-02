"""What a figure says: the words of its errors, axes, legend, and its description."""

from __future__ import annotations

import re
from io import BytesIO
from itertools import groupby
from typing import Any

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(8)
N = 120
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": ["Drug", "Placebo"] * (N // 2),
        "sex": ["Women"] * (N // 2) + ["Men"] * (N // 2),
        "days": np.ceil(RNG.exponential([500, 260] * (N // 2))).clip(max=900),
        "status": RNG.integers(0, 3, N),
        "score": RNG.normal(10, 2, N),
        "visit": ["Week 1", "Week 2", "Week 4"] * (N // 3),
    }
)
# The last one of each group is censored, so nothing is known after it.
PEOPLE.loc[:1, ["days", "status"]] = [900, 0]
DIED = {"time": "days", "event": {"status": 1}, "by": "arm"}


def survival(**more: Any) -> Any:
    return ts.plot.survival(PEOPLE, **{**DIED, **more})


def incidence(**more: Any) -> Any:
    words = {**DIED, "competing": {"status": 2}, **more}
    return ts.plot.cumulative_incidence(PEOPLE, **words)


def hazard(**more: Any) -> Any:
    return ts.plot.hazard(PEOPLE, **{**DIED, **more})


# ---- errors


def test_the_error_of_percent_of_proposes_only_words_that_work() -> None:
    bars = {"data": PEOPLE, "column": "sex", "id": "id", "by": "arm"}
    for said in ("N", "record", "column_n"):
        with pytest.raises(InputError, match=f"is no variable '{said}'") as error:
            ts.plot.bars(**bars, denominator_by=said)
        (rule,) = re.findall(r'denominator="(\w+)"', str(error.value))
        assert len(ts.plot.bars(**bars, denominator=rule).numbers)
    with pytest.raises(InputError, match="is no variable 'qq'") as error:
        ts.plot.bars(**bars, denominator_by="qq")
    names = re.findall(r"'(\w+)'", str(error.value).split("There are")[1])
    assert len(names) == len({*names}) and {*names} == {*PEOPLE.columns}


@pytest.mark.parametrize(
    "plot",
    [
        hazard(),
        ts.plot.means(PEOPLE, "score", x="visit", by="arm", id="id"),
        ts.plot.boxplot(PEOPLE, "score", x="visit", by="arm", id="id"),
    ],
    ids=["hazard", "means", "boxplot"],
)
def test_the_error_of_add_stats_proposes_a_call_that_works(plot: Any) -> None:
    with pytest.raises(InputError, match="has no statistics in the legend") as error:
        plot.add_stats("events")
    (word,) = re.findall(r'\.axis_table\("([^"]+)"\)', str(error.value))
    plot.axis_table(word)._layout_of()


def test_the_scale_of_the_y_axis_is_linear_or_log() -> None:
    plot = ts.plot.means(PEOPLE, "score", x="visit", id="id")
    with pytest.raises(InputError) as error:
        plot.y_axis(scale="equal")
    assert str(error.value) == "y_axis(): scale= is 'linear' or 'log', not 'equal'."
    said = [str(ts.plot.Figure.__dict__[w].__annotations__["scale"]) for w in AXES]
    assert ["equal" in s for s in said] == [True, False]
    plot.x_axis(scale="equal")._layout_of()


AXES = ("x_axis", "y_axis")


# ---- a time after the last one


@pytest.mark.parametrize("unit", [{}, {"display_unit": "months"}])
@pytest.mark.parametrize("draw", [survival, incidence])
def test_a_time_after_the_last_one_is_not_estimable_in_every_unit(
    draw: Any, unit: Any
) -> None:
    plot = draw(times=5000, time_unit="days", **unit)
    texts = plot._spec.results.texts
    assert {group: t["at 5000"] for (_, group), t in texts.items()} == {
        "Drug": "NE", "Placebo": "NE",
    }  # fmt: skip


@pytest.mark.parametrize("unit", [{}, {"display_unit": "months"}])
def test_it_is_0_if_everybody_had_the_event(unit: Any) -> None:
    data = PEOPLE.assign(status=1)
    words = {**DIED, "times": 5000, "time_unit": "days", **unit}
    texts = ts.plot.survival(data, **words)._spec.results.texts
    assert {t["at 5000"].split()[0] for t in texts.values()} == {"0.0"}
    texts = ts.plot.survival(data, **words, curve="events")._spec.results.texts
    assert {t["at 5000"].split()[0] for t in texts.values()} == {"100.0"}


@pytest.mark.parametrize("unit", [{}, {"display_unit": "months"}])
def test_the_table_says_the_same(unit: Any) -> None:
    table = ts.table(PEOPLE, columns="arm", id="id").add_survival(
        time="days", event={"status": 1}, times=5000, time_unit="days", **unit
    )
    assert "NE" in next(s for s in str(table).split("\n") if "5000" in s)


# ---- the description for people who cannot see the figure


def test_the_description_names_the_time_the_groups_and_the_medians() -> None:
    plot = survival(time_unit="days", display_unit="months")
    medians = [plot._spec.results.texts["", g]["median"] for g in ("Drug", "Placebo")]
    assert plot.alt == (
        "Kaplan-Meier curves, Time (months), 2 groups: Drug, Placebo. "
        f"Median (95% CI): Drug {medians[0]}; Placebo {medians[1]}"
    )
    assert re.fullmatch(r"[\d.]+ \([\d.]+, [\d.NE]+\)", medians[0])
    assert repr(plot).startswith(
        "Kaplan-Meier curves, Time (months), 2 groups: Drug, Placebo, 7.2 x "
    )


def test_it_names_only_medians_that_are_printed() -> None:
    plot = survival()
    for other in (plot.add_stats("events"), plot.add_stats(visible=False)):
        assert other.alt == "Kaplan-Meier curves, days, 2 groups: Drug, Placebo"
    assert "Median (95% CI): Drug" in plot.add_stats("events", "median").alt
    assert "Drug" not in plot.group("Drug", visible=False).alt.split("Median")[1]


def test_it_names_the_panel_of_a_median() -> None:
    alt = survival(panels="sex").alt
    for panel in ("Men", "Women"):
        assert f"{panel}, Drug " in alt and f"{panel}, Placebo " in alt


def test_one_group_has_no_name() -> None:
    plot = survival(by=None)
    (median,) = (t["median"] for t in plot._spec.results.texts.values())
    assert plot.alt == (
        f"Kaplan-Meier curves, days, 1 group. Median (95% CI): {median}"
    )


def test_the_other_figures_of_a_time_name_their_groups_too() -> None:
    unit = {"time_unit": "days", "display_unit": "months"}
    assert hazard(**unit).alt == "Hazard rate, Time (months), 2 groups: Drug, Placebo"
    assert incidence(**unit).alt == (
        "Cumulative incidence of the event, Time (months), 2 groups: Drug, Placebo"
    )


# ---- one name for one thing


@pytest.mark.parametrize(
    ("unit", "label"),
    [
        ({}, "Hazard rate"),
        ({"time_unit": "days"}, "Hazard rate (events per subject-day)"),
        (
            {"time_unit": "days", "display_unit": "months"},
            "Hazard rate (events per subject-month)",
        ),
    ],
)
def test_the_hazard_rate_has_one_name(unit: Any, label: str) -> None:
    assert hazard(**unit)._spec.panels[0].y.label == label


# ---- the lines of the legend


def dashes(plot: Any) -> list[int]:
    """How many pieces of a line each key of the legend shows, in the picture."""
    from PIL import Image

    page = plot._layout_of()
    picture = Image.open(BytesIO(plot._bytes("png"))).convert("L")
    dark = np.asarray(picture) < 200
    scale = picture.width / page.width
    out = []
    for key in page.keys:
        row = dark[round((page.height - key.y) * scale)]
        here = row[round(key.x * scale) - 1 : round((key.x + key.size) * scale) + 1]
        out.append(sum(ink for ink, _ in groupby(here)))
    return out


@pytest.mark.parametrize("width", [1, 2, 3, 5])
@pytest.mark.parametrize("style", ["dashed", "dashdot", (8, 2), (12, 4)])
def test_the_legend_shows_a_gap_of_a_dashed_line(width: float, style: Any) -> None:
    table = PEOPLE.assign(day=PEOPLE["visit"].str[5:].astype(int))
    plot = ts.plot.lines(table, "score", x="day", by="arm", id="id", stats="mean")
    plot = plot.means(linestyle=style, linewidth=width)
    assert min(dashes(plot)) >= 2
