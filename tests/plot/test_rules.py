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
from tabsummary._old_plot import _colors
from tabsummary._old_plot._read import time_label
from tabsummary._old_plot._visits import times_in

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
OF = {"id": "id", "out_of": PEOPLE}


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
    "radar": of_events("radar", "term"),
    "volcano": of_events("volcano", "term", compare="Arm A"),
    "pairs": of_people("pairs", ["x", "y", "days"]),
    "bland_altman": of_people("bland_altman", "x", "y"),
    "qq": of_people("qq", "x"),
    "roc": of_people("roc", "x", event={"ill": "yes"}),
    "dose_response": of_people("dose_response", "y", dose="dose"),
    "upset": of_events("upset", "term"),
}  # fmt: skip


def draw(name: str, **words: Any) -> Any:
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
}


def looks(plot: Any) -> dict[str, dict[str, Any]]:
    """What the legend shows for each arm."""
    entries = [e for page in plot.pages for s in page.sections for e in s.entries]
    return {e.label[:5]: dict(e.look) for e in entries if e.label.startswith("Arm ")}


# ---- 1. the legend stands below the plot and its table, above the notes


@pytest.mark.parametrize("name", [*BY_GROUP, *OTHERS])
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


@pytest.mark.parametrize("name", [n for n in BY_GROUP if n != "volcano"])
def test_a_group_keeps_its_look_when_another_is_left_out(name: str) -> None:
    every = looks(draw(name))
    two = {"arm": ["Arm A", "Arm C"]}
    some = looks(draw(name, where=two))
    assert "Arm C" in some and "Arm B" not in some
    assert some["Arm C"] == every["Arm C"]
    place = list("ABC").index("C")
    known = _colors.LINES[place], _colors.FILLS[place]
    assert _color(some["Arm C"]) in known


def test_a_group_keeps_its_look_with_levels_and_an_own_order() -> None:
    order = ["Arm C", "Arm A", "Arm B"]
    subjects = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": order})
    every = looks(subjects.plot.qq("x"))
    assert every["Arm C"]["color"] == _colors.LINES[0]
    some = looks(subjects.plot.qq("x", levels={"arm": ["Arm B", "Arm C"]}))
    assert some == {k: every[k] for k in some}
    assert len(some) == 2
    # Without what was said before, the order that the user writes gives the looks.
    alone = looks(ts.plot.qq(PEOPLE, "x", id="id", by="arm", levels={"arm": order}))
    assert alone == every


def test_groups_of_two_columns_keep_their_look_too() -> None:
    def colors(**words: Any) -> dict[str, str]:
        plot = ts.plot.qq(PEOPLE, "x", id="id", **words)
        (section,) = plot._draft.sections
        return {e.label: e.look["color"] for e in section.entries}

    both = colors(by=["arm", "ill"])
    assert len({*both.values()}) == 6
    some = colors(by=["arm", "ill"], where={"arm": ["Arm A", "Arm C"]})
    assert some == {k: both[k] for k in some}


@pytest.mark.parametrize("name", BY_GROUP)
def test_groups_differ_without_color(name: str) -> None:
    grey = set()
    for look in looks(draw(name)).values():
        if "facecolor" in look:  # areas: far apart from light to dark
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


def test_twenty_groups_have_twenty_looks() -> None:
    plot = draw("qq", data=MANY)
    entries = [e for s in plot.pages[0].sections for e in s.entries]
    entries = [e for e in entries if "ensored" not in e.label]
    assert len(entries) == 20
    assert len({repr(sorted(e.look.items(), key=str)) for e in entries}) == 20
    assert not any("same look" in note for note in plot.notes)


def test_a_figure_says_if_groups_cannot_be_told_apart() -> None:
    more = pd.DataFrame({"arm": [f"{i:03d}" for i in range(70)], "x": range(70)})
    plot = ts.plot.qq(more, "x", by="arm")
    assert plot.notes[-1].startswith("70 groups are too many to tell")
    assert not any("same look" in n for n in ts.plot.qq(
        more, "x", by="arm", legend=False).notes)  # fmt: skip


# ---- 3. counts, percent and probabilities start at 0


@pytest.mark.parametrize(
    "name",
    ["roc", "upset"],
)
def test_the_axis_of_a_share_starts_at_0(name: str) -> None:
    ax = draw(name).pages[0].axes[0]
    low, high = ax.get_ylim()
    assert low == 0
    if name == "roc":
        assert high in (1, 100)


def test_the_axis_across_starts_at_0_too() -> None:
    two = {"arm": ["Arm A", "Arm C"]}
    left, right = of_events("butterfly", "term")(where=two).pages[0].axes[:2]
    assert 0 in left.get_xlim() and 0 in right.get_xlim()


# ---- 4. the same unit on both axes


def _square(plot: Any) -> bool:
    ax = plot.pages[0].axes[0]
    drawn(plot.pages[0])
    box = ax.get_position()
    width, height = plot.pages[0].get_size_inches()
    same = bool(ax.get_xlim() == ax.get_ylim())
    return same and abs(box.width * width - box.height * height) < 0.01


@pytest.mark.parametrize("log", [False, True])
@pytest.mark.parametrize("name", ["roc"])
def test_one_unit_has_one_scale_and_the_line_of_equality(name: str, log: bool) -> None:
    words: dict[str, Any] = {}
    if log and name != "roc":
        words |= {"x_axis": "log", "y_axis": "log"}
    plot = draw(name, **words)
    assert _square(plot)
    lines = [np.asarray(v.get_xydata()) for v in plot.pages[0].axes[0].lines]
    assert any(len(v) == 2 and (v[:, 0] == v[:, 1]).all() for v in lines)


# ---- 5. visits stand at their time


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


# ---- 6. light lines behind the data, nothing decorative


ACROSS = (
    "volcano", "bland_altman", "qq", "roc",
    "pairs",
)  # fmt: skip


# The rings of a radar plot are its light lines, and matplotlib knows no grid there.
@pytest.mark.parametrize("name", [n for n in BY_GROUP if n != "radar"])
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
    if name not in ACROSS:  # nobody reads a value from a line at a visit
        assert not across


# ---- 7. a title names the quantity and its unit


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
    "qq": "x",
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


ONE = pd.DataFrame(
    [
        {"id": i, "arm": "Blinded", "visit": f"Week {w}", "x": i + w, "y": i - w,
         "part": "ab"[i % 2]}
        for i in range(12) for w in (1, 2)
    ]
)  # fmt: skip
FIRST = ONE[ONE["visit"] == "Week 1"]
WITH_LEGEND = {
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


# ---- 5b. at equal distances, a number of the user is still a day


# ---- words that would do nothing, or the wrong thing, are refused


def test_percent_adds_only_the_sign_in_the_other_figures_too() -> None:
    def marks(plot: Any, which: str) -> list[str]:
        axis = getattr(plot.pages[0].axes[0], f"{which}axis")
        return [t.get_text() for t in axis.get_ticklabels()]

    two = PEOPLE[PEOPLE["arm"] != "Arm B"]
    figures: dict[str, tuple[str, Callable[..., Any]]] = {
        "states": ("y", OTHERS["states"]),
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
@pytest.mark.parametrize("name", ["bland_altman"])
def test_words_of_a_log_axis_need_one(name: str, said: Any, word: str) -> None:
    with pytest.raises(InputError, match=f'y_axis=: "{word}".*"scale": "log"'):
        draw(name, y_axis=said)


@pytest.mark.parametrize("wrong", [0, -2, 2.5, True, "10"])
@pytest.mark.parametrize("name", ["heatmap"])
def test_rows_of_a_page_are_a_whole_number(name: str, wrong: Any) -> None:
    figure = OTHERS.get(name) or BY_GROUP[name]
    with pytest.raises(InputError, match="per_page=: write a whole number, 1 or more"):
        figure(per_page=wrong)


NOBODY = {"x": ">1000"}


@pytest.mark.parametrize(
    "name",
    ["pairs", "bland_altman", "qq", "roc", "dose_response"],
)  # fmt: skip
@pytest.mark.filterwarnings("ignore:event=. end never holds 1")
def test_a_choice_without_rows_is_an_error(name: str) -> None:
    levels = {"levels": {"arm": ["Arm A", "Arm B"]}}
    with pytest.raises(InputError, match="where=: no rows are left"):
        draw(name, where=NOBODY, **levels)
