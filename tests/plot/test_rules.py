"""The rules that every figure follows, as clinical study reports draw them.

One test for each rule, over the figures it holds for. What no test here sees: that a
legend reads well, and that nothing decorative is added in one figure only.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import drawn

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary.plot import _colors
from tabsummary.plot._read import time_label
from tabsummary.plot._visits import times_in

N = 60
RNG = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": [f"Arm {'ABC'[i % 3]}" for i in range(N)],
        "x": RNG.uniform(10, 40, N).round(1),
        "days": RNG.integers(5, 300, N),
        "end": RNG.integers(0, 3, N),
        "dose": [(0, 5, 10, 20)[i // 3 % 4] for i in range(N)],
        "stage": [("II", "III", "IV")[i // 5 % 3] for i in range(N)],
        "high": 40.0,
    }
)
PEOPLE["y"] = (PEOPLE["x"] * RNG.uniform(0.8, 1.3, N)).round(1)
PEOPLE["ill"] = np.where(PEOPLE["y"] + RNG.normal(0, 8, N) > 25, "yes", "no")
WEEKS = {"Baseline": 0, "Week 2": 2, "Week 4": 4, "Week 8": 8, "Week 24": 24}
VISITS = pd.DataFrame(
    [
        {"id": i, "visit": name, "week": week, "value": 20 + week / 4 + i % 7}
        for i in range(N)
        for name, week in WEEKS.items()
    ]
).merge(PEOPLE[["id", "arm"]])
EVENTS = pd.DataFrame(
    [
        {"id": i, "term": term, "grade": ("Mild", "Severe")[i % 2]}
        for i in range(N)
        for k, term in enumerate(("Rash", "Cough", "Pain"))
        if (i + k) % (k + 2) == 0
    ]
)
LABS = pd.DataFrame(
    [
        {"id": i, "test": test, "day": 8, "value": value, "upper": 40}
        for i in range(N)
        for test, value in (("ALT", 20.0 + 3 * i), ("BILI", 10.0 + 2 * i))
    ]
).merge(PEOPLE[["id", "arm"]])
OF = {"id": "id", "out_of": PEOPLE}
UP = {"event": {"end": 1}, "time_unit": "days"}


def of_people(name: str, *what: Any, **more: Any) -> Callable[..., Any]:
    def draw(**words: Any) -> Any:
        data = words.pop("data", PEOPLE)
        said = {"id": "id", "by": "arm", **more, **words}
        return getattr(ts.plot, name)(data, *what, **said)

    return draw


def of_events(name: str, *what: Any, **more: Any) -> Callable[..., Any]:
    def draw(**words: Any) -> Any:
        subjects = PEOPLE
        if "where" in words:  # it would pick rows of the events
            subjects = ts.subject_data(PEOPLE, id="id", by="arm", **words)
            words = {}
        else:
            words = {"id": "id", "by": "arm", **words}
        said = {"out_of": subjects, **more, **words}
        return getattr(ts.plot, name)(EVENTS, *what, **said)

    return draw


BY_GROUP: dict[str, Callable[..., Any]] = {
    "survival": of_people("survival", time="days", **UP),
    "cumulative_incidence": of_people(
        "cumulative_incidence", time="days", competing={"end": 2}, **UP
    ),
    "hazard": of_people("hazard", time="days", **UP),
    "radar": of_events("radar", "term"),
    "dots": of_events("dots", "term"),
    "volcano": of_events("volcano", "term", compare="Arm A"),
    "waterfall": of_people("waterfall", "x"),
    "swimmer": of_people("swimmer", "days", color="arm", by=None),
    "spider": of_people("spider", "value", "week"),
    "means": of_people("means", "value", time="visit"),
    "lines": of_people("lines", "value", time="visit"),
    "concentration": of_people("concentration", "value", time="week"),
    "bars": of_events("bars", "term"),
    "boxplot": of_people("boxplot", "value", time="visit"),
    "histogram": of_people("histogram", "x"),
    "ecdf": of_people("ecdf", "x"),
    "scatter": of_people("scatter", "x", "y"),
    "pairs": of_people("pairs", ["x", "y", "days"]),
    "bland_altman": of_people("bland_altman", "x", "y"),
    "qq": of_people("qq", "x"),
    "roc": of_people("roc", "x", event={"ill": "yes"}),
    "dose_response": of_people("dose_response", "y", dose="dose"),
    "shift": of_people("shift", "y", start="x", high="high"),
    "hys_law": of_people(
        "hys_law", "value", test="test", liver="ALT", bilirubin="BILI", upper="upper",
        time="day",
    ),
    "upset": of_events("upset", "term"),
}  # fmt: skip
TABLES = {
    "means": VISITS, "lines": VISITS, "concentration": VISITS, "boxplot": VISITS,
    "spider": VISITS, "hys_law": LABS,
}  # fmt: skip


def draw(name: str, **words: Any) -> Any:
    if name in TABLES:
        words = {"data": TABLES[name], **words}
    return BY_GROUP[name](**words)


OTHERS: dict[str, Callable[..., Any]] = {
    "heatmap": lambda **w: ts.plot.heatmap(
        VISITS, "value", rows="arm", columns="visit", **w
    ),
    "missing": lambda **w: ts.plot.missing(
        PEOPLE.assign(x=PEOPLE["x"].where(PEOPLE["x"] > 20)), ["x", "y"], id="id", **w
    ),
    "sankey": lambda **w: ts.plot.sankey(PEOPLE, ["stage", "ill"], id="id", **w),
    "states": lambda **w: ts.plot.states(
        PEOPLE.assign(start=0), "stage", start="start", end="days", id="id", **w
    ),
    "sunburst": lambda **w: ts.plot.sunburst(EVENTS, ["grade", "term"], **OF, **w),
    "bars of parts": lambda **w: ts.plot.bars(
        PEOPLE, "stage", stack=True, by="arm", id="id", **w
    ),
}


def looks(plot: Any) -> dict[str, dict[str, Any]]:
    """What the legend shows for each arm."""
    entries = [e for page in plot.pages for s in page.sections for e in s.entries]
    return {e.label[:5]: dict(e.look) for e in entries if e.label.startswith("Arm ")}


# ---- 1. the legend stands below the plot and its table, above the notes


@pytest.mark.parametrize("name", [n for n in [*BY_GROUP, *OTHERS] if n != "histogram"])
@pytest.mark.parametrize("place", [None, "top"])
def test_the_legend_stands_below_the_plot(name: str, place: str | None) -> None:
    words = {} if place is None else {"legend": place}
    plot = OTHERS[name](**words) if name in OTHERS else draw(name, **words)
    page = plot.pages[0]
    renderer = drawn(page)
    labels = {e.label for s in page.sections for e in s.entries}
    boxes = [
        t.get_window_extent(renderer) for t in page.texts if t.get_text() in labels
    ]
    assert boxes, "no legend"
    whole = [ax.get_tightbbox(renderer) for ax in page.axes]
    if place == "top":
        assert min(b.y0 for b in boxes) > max(b.y1 for b in whole) - 1
        return
    assert max(b.y1 for b in boxes) < min(b.y0 for b in whole) + 1
    start = plot.notes[0][:20] if plot.notes else "no note"
    for note in [t for t in page.texts if t.get_text().startswith(start)]:
        assert note.get_window_extent(renderer).y1 < min(b.y0 for b in boxes)


# ---- 2. one look for each group, also in grey print


def _color(look: dict[str, Any]) -> Any:
    return look.get("facecolor") or look.get("color") or look.get("markerfacecolor")


@pytest.mark.parametrize(
    "name", [n for n in BY_GROUP if n not in ("histogram", "swimmer", "volcano")]
)
def test_a_group_keeps_its_look_when_another_is_left_out(name: str) -> None:
    every = looks(draw(name))
    two = {"arm": ["Arm A", "Arm C"]}
    some = looks(draw(name, where=two))
    if name == "dots":  # two groups share a row, so the second symbol is empty
        for look in (*every.values(), *some.values()):
            for word in set(look) - {"marker", "color"}:
                del look[word]
    assert "Arm C" in some and "Arm B" not in some
    assert some["Arm C"] == every["Arm C"]
    place = list("ABC").index("C")
    known = _colors.LINES[place], _colors.FILLS[place]
    assert _color(some["Arm C"]) in known


def test_a_group_keeps_its_look_with_levels_and_an_own_order() -> None:
    order = ["Arm C", "Arm A", "Arm B"]
    subjects = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": order})
    every = looks(subjects.plot.ecdf("x"))
    assert every["Arm C"]["color"] == _colors.LINES[0]
    some = looks(subjects.plot.ecdf("x", levels={"arm": ["Arm B", "Arm C"]}))
    assert some == {k: every[k] for k in some}
    assert len(some) == 2
    # Without what was said before, the order that the user writes gives the looks.
    alone = looks(ts.plot.ecdf(PEOPLE, "x", id="id", by="arm", levels={"arm": order}))
    assert alone == every


def test_two_columns_and_joined_groups_keep_their_look_too() -> None:
    def colors(**words: Any) -> dict[str, str]:
        plot = ts.plot.ecdf(PEOPLE, "x", id="id", **words)
        (section,) = plot._draft.sections
        return {e.label: e.look["color"] for e in section.entries}

    both = colors(by=["arm", "ill"])
    assert len({*both.values()}) == 6
    some = colors(by=["arm", "ill"], where={"arm": ["Arm A", "Arm C"]})
    assert some == {k: both[k] for k in some}
    pool = {"Any": ["Arm A", "Arm C"]}
    joined = colors(by="arm", pool=pool, total="All")
    assert [*joined.values()] == [*_colors.LINES[:5]]


@pytest.mark.parametrize("name", [n for n in BY_GROUP if n != "histogram"])
def test_groups_differ_without_color(name: str) -> None:
    grey = set()
    for look in looks(draw(name)).values():
        if "facecolor" in look:  # bars: far apart from light to dark
            light = _colors.brightness(look["facecolor"])
            grey.add((round(light, 1), look.get("hatch")))
        else:
            grey.add((str(look.get("linestyle")), look.get("marker")))
    assert len(grey) == 3 - (name == "volcano")  # there one group is the reference


def test_a_line_and_a_bar_of_one_group_have_one_hue() -> None:
    from matplotlib.colors import rgb_to_hsv, to_rgb

    for line, fill in zip(_colors.LINES, _colors.FILLS, strict=False):
        a, b = (rgb_to_hsv(to_rgb(c))[0] for c in (line, fill))
        assert min(abs(a - b), 1 - abs(a - b)) < 0.09, (line, fill)


MANY = PEOPLE.assign(arm=[f"Arm {i % 20 + 1:02d}" for i in range(N)])
MANY_VISITS = VISITS.drop(columns="arm").merge(MANY[["id", "arm"]])


@pytest.mark.parametrize(
    "name", ["survival", "lines", "means", "boxplot", "ecdf", "scatter", "bars"]
)
def test_twenty_groups_have_twenty_looks(name: str) -> None:
    if name == "bars":
        plot = ts.plot.bars(MANY, "ill", by="arm", id="id", lying=True)
    else:
        plot = draw(name, data=MANY_VISITS if name in TABLES else MANY)
    entries = [e for s in plot.pages[0].sections for e in s.entries]
    entries = [e for e in entries if "ensored" not in e.label]
    assert len(entries) == 20
    assert len({repr(sorted(e.look.items(), key=str)) for e in entries}) == 20
    assert not any("same look" in note for note in plot.notes)


def test_a_figure_says_if_groups_cannot_be_told_apart() -> None:
    more = pd.DataFrame({"arm": [f"{i:03d}" for i in range(70)], "x": range(70)})
    plot = ts.plot.ecdf(more, "x", by="arm")
    assert plot.notes[-1].startswith("70 groups are too many to tell")
    assert not any("same look" in n for n in ts.plot.ecdf(
        more, "x", by="arm", legend=False).notes)  # fmt: skip


# ---- 3. counts, percent and probabilities start at 0


@pytest.mark.parametrize(
    "name",
    ["survival", "cumulative_incidence", "bars", "histogram", "ecdf", "roc", "upset"],
)
def test_the_axis_of_a_share_starts_at_0(name: str) -> None:
    ax = draw(name).pages[0].axes[0]
    low, high = ax.get_ylim()
    assert low == 0
    if name in ("survival", "ecdf", "roc"):
        assert high in (1, 100)


def test_the_axis_across_starts_at_0_too() -> None:
    assert draw("dots").pages[0].axes[0].get_xlim()[0] == 0
    assert draw("bars", lying=True).pages[0].axes[0].get_xlim()[0] == 0
    two = {"arm": ["Arm A", "Arm C"]}
    left, right = of_events("butterfly", "term")(where=two).pages[0].axes[:2]
    assert 0 in left.get_xlim() and 0 in right.get_xlim()


def test_measured_values_follow_the_data() -> None:
    assert draw("means").pages[0].axes[0].get_ylim()[0] > 0
    assert draw("means", y_axis={"min": 0}).pages[0].axes[0].get_ylim()[0] == 0


# ---- 4. the same unit on both axes


UNITS = {"x": "Method 1 (mg/L)", "y": "Method 2 (mg/L)"}


def _square(plot: Any) -> bool:
    ax = plot.pages[0].axes[0]
    drawn(plot.pages[0])
    box = ax.get_position()
    width, height = plot.pages[0].get_size_inches()
    same = bool(ax.get_xlim() == ax.get_ylim())
    return same and abs(box.width * width - box.height * height) < 0.01


@pytest.mark.parametrize("log", [False, True])
@pytest.mark.parametrize("name", ["shift", "scatter", "roc"])
def test_one_unit_has_one_scale_and_the_line_of_equality(name: str, log: bool) -> None:
    words: dict[str, Any] = {"labels": UNITS} if name == "scatter" else {}
    if log and name != "roc":
        words |= {"x_axis": "log", "y_axis": "log"}
    plot = draw(name, **words)
    assert _square(plot)
    lines = [np.asarray(v.get_xydata()) for v in plot.pages[0].axes[0].lines]
    assert any(len(v) == 2 and (v[:, 0] == v[:, 1]).all() for v in lines)


@pytest.mark.parametrize(
    "words",
    [
        {},
        {"labels": {"x": "Weight (kg)", "y": "Height (cm)"}},
        {"labels": UNITS, "y_axis": {"min": 0}},
        {"labels": UNITS, "x_axis": "log"},
        {"labels": UNITS, "y_axis": {"label": "Method 2 (mmol/L)"}},
    ],
)
def test_other_units_and_own_limits_leave_the_axes_alone(words: dict[str, Any]) -> None:
    plot = draw("scatter", **words)
    assert not _square(plot)
    assert not any("equal" in note for note in plot.notes)


def test_one_unit_with_far_values_leaves_the_axes_alone() -> None:
    far = PEOPLE.assign(y=PEOPLE["y"] * 50)
    assert not _square(draw("scatter", data=far, labels=UNITS))


# ---- 5. visits stand at their time


def _places(plot: Any) -> dict[str, float]:
    ax = plot.pages[0].axes[0]
    texts = [t.get_text().replace("\n", " ") for t in ax.get_xticklabels()]
    return dict(zip(texts, ax.get_xticks(), strict=True))


@pytest.mark.parametrize("name", ["means", "lines", "boxplot"])
def test_visits_stand_at_their_week(name: str) -> None:
    # Without room for all names there are numbers, with the unit in the title.
    assert [*_places(draw(name, by=None)).values()] == [*WEEKS.values()]
    even = {k: i for i, k in enumerate(WEEKS)}
    assert _places(draw(name, by=None, x_axis="steps")) == even
    assert _places(draw(name, by=None, x_axis={"scale": "steps"})) == even
    apart = draw(name, by=None, time="week", x_axis="steps")
    assert [*_places(apart).values()] == [0, 1, 2, 3, 4]


def test_names_without_a_time_keep_equal_steps() -> None:
    names = dict(
        zip(WEEKS, ["Visit 1", "Visit 2", "Visit 3", "Visit 4", "Visit 5"], strict=True)
    )
    plot = draw("means", data=VISITS.assign(visit=VISITS["visit"].map(names)))
    assert [*_places(plot).values()] == [0, 1, 2, 3, 4]


def test_a_last_visit_without_a_time_is_said() -> None:
    data = VISITS.assign(visit=VISITS["visit"].replace({"Week 24": "End of study"}))
    order = {"visit": [*[*WEEKS][:-1], "End of study"]}
    plot = draw("means", data=data, levels=order)
    assert _places(plot)["End of study"] == pytest.approx(
        8 + 8 / 3
    )  # one middle step more
    note = "Not drawn to scale (no time in the name): End of study."
    assert note in plot.notes


def test_names_without_room_become_numbers_with_the_unit() -> None:
    more = VISITS[VISITS["week"] == 4].assign(visit="Week 5")
    more = pd.concat([VISITS, more, more.assign(visit="Week 6")])
    plot = draw("means", data=more, panels="arm", by=None)
    ax = plot.pages[0].axes[0]
    assert ax.get_xlabel() == "Time (weeks)"
    assert {t.get_text() for t in ax.get_xticklabels()} <= {*"024568", "24"}


def test_an_own_title_keeps_the_unit_in_the_names() -> None:
    plot = draw("means", by=None, x_axis={"label": "Visit"})
    assert "Week 24" in _places(plot)


@pytest.mark.parametrize(
    ("names", "places", "unit"),
    [
        (["Baseline", "Week 2", "Week 24"], [0, 2, 24], "weeks"),
        (["Week -2", "Baseline", "Wk 2"], [-2, 0, 2], "weeks"),
        (["D1", "D15"], [1, 15], "days"),
        (["Pre-dose", "0.5 h", "2 hours"], [0, 0.5, 2], "hours"),
        (["Day 1", "Week 2", "Month 2"], [1, 14, 60.875], ""),
        (["30 min", "1 h"], [30, 60], ""),
        (["M3", "M6"], [3, 6], "months"),
        (["Screening", "Week 1", "Week 2", "End"], [None, 1, 2, None], "weeks"),
        (["Visit 1", "Visit 2"], None, ""),
        (["Cycle 1 Day 1", "Cycle 2 Day 1"], None, ""),
        (["Week 4", "Week 2"], None, ""),
        (["Week 2", "Early stop", "Week 4"], None, ""),
        (["3 m", "6 m"], None, ""),
        (["Baseline", "Last"], None, ""),
        ([], None, ""),
    ],
)
def test_the_time_in_the_names(
    names: list[str], places: list[float | None] | None, unit: str
) -> None:
    assert times_in(names) == (places, unit)


@pytest.mark.parametrize("name", ["scatter", "ecdf", "survival", "histogram"])
def test_steps_are_for_visits_only(name: str) -> None:
    with pytest.raises(InputError, match='x_axis=: the scale "steps" is for visits'):
        draw(name, x_axis="steps")


# ---- 6. light lines behind the data, nothing decorative


ACROSS = (
    "dots", "volcano", "scatter", "bland_altman", "qq", "roc", "shift", "hys_law",
    "pairs",
)  # fmt: skip


# The rings of a radar plot are its light lines, and matplotlib knows no grid there.
@pytest.mark.parametrize("name", [n for n in BY_GROUP if n not in ("swimmer", "radar")])
def test_light_lines_behind_the_data_and_no_frame(name: str) -> None:
    from matplotlib.colors import to_hex

    plot = draw(name)
    ax = plot.pages[0].axes[0]
    drawn(plot.pages[0])
    assert not ax.spines["top"].get_visible()
    assert not ax.spines["right"].get_visible()
    assert ax.get_axisbelow() is True
    up = [g for g in ax.get_ygridlines() if g.get_visible()]
    across = [g for g in ax.get_xgridlines() if g.get_visible()]
    assert up or across
    for one in [*up, *across]:
        assert to_hex(one.get_color()).upper() == _colors.GRID
        assert one.get_linewidth() < 0.8
    if name not in (*ACROSS, "ecdf"):  # nobody reads a value from a line at a visit
        assert not across


# ---- 7. a title names the quantity and its unit


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("survival", {}),
        ("cumulative_incidence", {}),
        ("swimmer", {"time_unit": "days"}),
        ("spider", {"time_unit": "weeks", "show_in": "days"}),
    ],
)
def test_time_has_a_name_and_its_unit(name: str, words: dict[str, Any]) -> None:
    plot = draw(name, **words)
    assert plot.pages[0].axes[0].get_xlabel() == "Time (days)"
    column = "week" if name == "spider" else "days"
    plot = draw(name, labels={column: "Overall survival"}, **words)
    assert plot.pages[0].axes[0].get_xlabel() == "Overall survival (days)"


@pytest.mark.parametrize(
    ("label", "unit", "title"),
    [
        ("Overall survival", "months", "Overall survival (months)"),
        ("OSDUR", "months", "Time (months)"),
        ("Overall survival (days)", "months", "Overall survival (months)"),
        ("Days since start", "weeks", "Weeks since start"),
        ("Study day", "days", "Study day"),
        ("Study day", "months", "Time (months)"),
        ("Survival (OS)", "weeks", "Survival (OS), weeks"),
        ("OSDUR", "", "OSDUR"),
    ],
)
def test_titles_of_time(label: str, unit: str, title: str) -> None:
    assert time_label(label, "OSDUR", unit) == title


# ---- an empty label leaves the name of a column out


NAMED = {
    "bars": "term", "ecdf": "x", "histogram": "x", "lines": "value",
    "means": "value", "boxplot": "value", "concentration": "value", "qq": "x",
    "scatter": "y", "shift": "y", "spider": "value", "waterfall": "x",
    "dose_response": "y",
}  # fmt: skip


@pytest.mark.parametrize("name", NAMED)
def test_an_empty_label_leaves_the_name_out(name: str) -> None:
    from reading import words

    column = NAMED[name]
    with_name = re.compile(rf"\b{column}\b")
    assert any(map(with_name.search, words(draw(name).pages[0])))
    plot = draw(name, labels={column: ""})
    left = [t for t in words(plot.pages[0]) if with_name.search(t)]
    assert not [t for t in left if t not in plot.notes and "the value" not in t]
    # A note is a sentence, so it still names the column.
    assert not any("  " in note or " ." in note for note in plot.notes)


def test_an_empty_label_leaves_the_rest_of_a_title() -> None:
    ax = draw("means", labels={"value": ""}).axes
    assert ax.get_ylabel() == "Mean (95% CI)"
    ax = draw("means", y_axis={"label": ""}).axes
    assert ax.get_ylabel() == ""
    empty = PEOPLE.copy()
    empty.attrs["labels"] = {"x": ""}  # a data set without a label, as SAS writes it
    assert ts.plot.ecdf(empty, "x").axes.get_xlabel() == "x"


def test_an_empty_label_leaves_the_title_of_the_legend_out() -> None:
    plot = ts.plot.bars(
        EVENTS, "term", stack="grade", labels={"grade": ""}, lying=True, **OF
    )
    assert [s.title for s in plot.pages[0].sections] == [""]


ONE = pd.DataFrame(
    [
        {"id": i, "arm": "Blinded", "visit": f"Week {w}", "x": i + w, "y": i - w,
         "part": "ab"[i % 2]}
        for i in range(12) for w in (1, 2)
    ]
)  # fmt: skip
FIRST = ONE[ONE["visit"] == "Week 1"]
WITH_LEGEND = {
    "means": lambda **k: ts.plot.means(ONE, "x", time="visit", id="id", **k),
    "lines": lambda **k: ts.plot.lines(ONE, "x", time="visit", id="id", **k),
    "concentration": lambda **k: ts.plot.concentration(
        ONE, "x", time="visit", id="id", **k
    ),
    "boxplot": lambda **k: ts.plot.boxplot(ONE, "x", time="visit", id="id", **k),
    "bars": lambda **k: ts.plot.bars(FIRST, "part", id="id", **k),
    "dots": lambda **k: ts.plot.dots(FIRST, "part", id="id", **k),
    "scatter": lambda **k: ts.plot.scatter(FIRST, "x", "y", id="id", **k),
    "ecdf": lambda **k: ts.plot.ecdf(FIRST, "x", id="id", **k),
    "qq": lambda **k: ts.plot.qq(FIRST, "x", id="id", **k),
    "bland_altman": lambda **k: ts.plot.bland_altman(FIRST, "x", "y", id="id", **k),
}


@pytest.mark.parametrize("name", [*WITH_LEGEND])
def test_a_legend_for_one_group_is_drawn_if_the_user_wants_it(name):
    def legend(**more):
        page = WITH_LEGEND[name](**more).pages[0]
        return [e.label for s in page.sections for e in s.entries]

    assert legend(by="arm") == []
    assert legend(legend=True) == []  # there is no name to show
    for place in (True, "right"):
        (one,) = legend(by="arm", legend=place)
        assert one.startswith("Blinded")


def test_one_named_group_has_its_name_below_its_box():
    def names(**more):
        ax = ts.plot.boxplot(FIRST, "x", id="id", **more).pages[0].axes[0]
        return [t.get_text() for t in ax.get_xticklabels()]

    assert names(by="arm") == ["Blinded"]
    assert names() == [""]


# ---- 5b. at equal distances, a number of the user is still a day


@pytest.mark.parametrize("name", ["means", "lines", "boxplot"])
@pytest.mark.parametrize("time", ["week", "visit"])
def test_marks_at_equal_distances_are_days_and_not_places(name: str, time: str) -> None:
    def marks(**axis: Any) -> dict[str, float]:
        x = {"scale": "steps", **axis}
        return _places(draw(name, by=None, time=time, x_axis=x))

    assert marks(ticks=[0, 4, 24]) == {"0": 0, "4": 2, "24": 4}
    assert marks(ticks="every 8") == {"0": 0, "8": 3, "16": 3.5, "24": 4}
    assert marks(ticks={"Start": 0, "End": 24}) == {"Start": 0, "End": 4}
    assert marks(ticks=["Week 8"] if time == "visit" else [8]) in (
        {"Week 8": 3}, {"8": 3},
    )  # fmt: skip
    shown = draw(name, by=None, time=time, x_axis={"scale": "steps", "max": 8})
    assert max(_places(shown).values()) == 3
    assert shown.pages[0].axes[0].get_xlim()[1] < 4


def test_lines_at_equal_distances_stand_at_their_day() -> None:
    plot = draw("means", by=None, time="week", x_axis="steps", x_lines={6: "Dose"})
    at = [float(v.get_xdata()[0]) for v in plot.axes.lines if len(v.get_xdata()) == 2]
    assert 2.5 in at


def test_a_mark_beyond_the_end_names_the_day() -> None:
    x = {"scale": "steps", "max": 8, "ticks": [0, 24]}
    with pytest.raises(InputError, match="the mark 24 lies beyond"):
        draw("means", by=None, time="week", x_axis=x)


# ---- words that would do nothing, or the wrong thing, are refused


@pytest.mark.parametrize("name", ["survival", "cumulative_incidence", "ecdf"])
def test_percent_adds_only_the_sign_to_an_axis_in_percent(name: str) -> None:
    def marks(**words: Any) -> list[str]:
        ax = draw(name, **words).pages[0].axes[0]
        return [t.get_text() for t in ax.get_yticklabels()]

    assert marks(y_axis={"show": "percent"}) == [f"{t}%" for t in marks()]


def test_percent_adds_only_the_sign_in_the_other_figures_too() -> None:
    def marks(plot: Any, which: str) -> list[str]:
        axis = getattr(plot.pages[0].axes[0], f"{which}axis")
        return [t.get_text() for t in axis.get_ticklabels()]

    two = PEOPLE[PEOPLE["arm"] != "Arm B"]
    figures: dict[str, tuple[str, Callable[..., Any]]] = {
        "states": ("y", OTHERS["states"]),
        "histogram": ("y", lambda **w: draw("histogram", stats="percent", **w)),
        "bars": ("y", lambda **w: draw("bars", **w)),
        "lying bars": ("x", lambda **w: draw("bars", lying=True, **w)),
        "dots": ("x", lambda **w: draw("dots", **w)),
        "butterfly": ("x", lambda **w: ts.plot.butterfly(
            EVENTS[EVENTS["id"].isin(two["id"])], "term", id="id", out_of=two,
            by="arm", **w)),
        "dose_response": (
            "y", lambda **w: of_people(
                "dose_response", dose="dose", event={"ill": "yes"})(**w),
        ),
    }  # fmt: skip
    for name, (which, figure) in figures.items():
        said = marks(figure(**{f"{which}_axis": {"show": "percent"}}), which)
        assert said == [f"{t}%" for t in marks(figure(), which)], name


@pytest.mark.parametrize(
    ("said", "word"),
    [
        ({"show": "power"}, "show"),
        ({"show": "exponent"}, "show"),
        ({"base": 2}, "base"),
    ],
)
@pytest.mark.parametrize("name", ["means", "ecdf", "spider", "waterfall"])
def test_words_of_a_log_axis_need_one(name: str, said: Any, word: str) -> None:
    with pytest.raises(InputError, match=f'y_axis=: "{word}".*"scale": "log"'):
        draw(name, y_axis=said)


def test_words_of_a_log_axis_count_for_the_log_one_of_two() -> None:
    for name in ("lines", "concentration"):
        ax = draw(name, scale="both", y_axis={"show": "power"}).pages[0].axes
        assert not any("^{" in t.get_text() for t in ax[0].get_yticklabels())
        assert all("^{" in t.get_text() for t in ax[1].get_yticklabels())


@pytest.mark.parametrize("wrong", [0, -2, 2.5, True, "10"])
@pytest.mark.parametrize("name", ["swimmer", "waterfall", "dots", "heatmap"])
def test_rows_of_a_page_are_a_whole_number(name: str, wrong: Any) -> None:
    figure = OTHERS.get(name) or BY_GROUP[name]
    with pytest.raises(InputError, match="per_page=: write a whole number, 1 or more"):
        figure(per_page=wrong)


NOBODY = {"x": ">1000"}


@pytest.mark.parametrize(
    "name",
    ["survival", "cumulative_incidence", "hazard", "waterfall", "swimmer", "histogram",
     "ecdf", "scatter", "pairs", "bland_altman", "qq", "roc", "dose_response", "shift"],
)  # fmt: skip
@pytest.mark.filterwarnings("ignore:event=. end never holds 1")
def test_a_choice_without_rows_is_an_error(name: str) -> None:
    levels = {"levels": {"arm": ["Arm A", "Arm B"]}} if name != "swimmer" else {}
    with pytest.raises(InputError, match="where=: no rows are left"):
        draw(name, where=NOBODY, **levels)


@pytest.mark.parametrize("name", [n for n in TABLES if n != "hys_law"])
def test_a_choice_without_visits_is_an_error(name: str) -> None:
    with pytest.raises(InputError, match="where=: no rows are left"):
        draw(name, by=None, where={"value": ">1000"})
    with pytest.raises(InputError, match="where=: no rows are left"):
        draw(name, out_of=PEOPLE, where={"value": ">1000"})


def test_nobody_with_an_event_is_a_result() -> None:
    from tabsummary import SummaryWarning

    with pytest.warns(SummaryWarning):
        plot = ts.plot.dots(EVENTS, "term", by="arm", **OF, where={"grade": "Fatal"})
    assert "No events" in {t.get_text() for t in plot.pages[0].axes[0].texts}
