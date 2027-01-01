"""The names of the groups stand in a legend, and a censored subject is a plus."""

import pandas as pd
import pytest
from looking import faults

import tabsummary as ts
from tabsummary.plot._measure import plain
from tabsummary.plot._paint import drawn

WEEKS = [0, 4, 8, 12]
APART = pd.DataFrame(
    [(i, arm, w, (20 if arm == "Drug" else 1) + i / 9 + w / 9, f"{w}")
     for arm in ("Drug", "Placebo") for i in range(8) for w in WEEKS],
    columns=["id", "arm", "week", "value", "visit"],
)  # fmt: skip
TIMES = pd.DataFrame(
    [(f"{arm}{i}", arm, first + i * step, [0, 1, 1, 2][i % 4])
     for arm, first, step in (("Drug", 20, 9), ("Placebo", 2, 2)) for i in range(12)],
    columns=["id", "arm", "days", "died"],
)  # fmt: skip
SEEN = {"time": "days", "event": {"died": 1}, "by": "arm"}
STATES = pd.DataFrame(
    [(i, v, "Ill" if v == "1" or i % 3 else "Well")
     for i in range(30) for v in ("1", "2")]
    + [(i, v, "Well") for i in range(30, 50) for v in ("1", "2")],
    columns=["id", "visit", "state"],
)  # fmt: skip

LINES = {
    "means": lambda: ts.plot.means(APART, "value", x="week", by="arm", id="id"),
    "survival": lambda: ts.plot.survival(TIMES, **SEEN),
    "incidence": lambda: ts.plot.cumulative_incidence(
        TIMES, competing={"died": 2}, **SEEN
    ),
    "ecdf": lambda: ts.plot.ecdf(APART, "value", by="arm", where={"week": 12}),
    "own": lambda: ts.plot.Figure(APART[APART["id"] == 0], x="week", by="arm").add_line(
        y="value"
    ),
    "sankey": lambda: ts.plot.sankey(STATES, "state", x="visit", id="id"),
}


def samples(page):
    return {k.entry.label for k in page.keys if k.entry.part != "censored"}


@pytest.mark.parametrize("name", LINES)
def test_the_names_stand_in_a_legend_below_the_plot(name):
    page = LINES[name]()._layout_of()
    assert faults(page) == []
    names = {"Ill", "Well"} if name == "sankey" else {"Drug", "Placebo"}
    assert samples(page) == names
    floor = min((p.bottom for p in page.plots), default=page.height / 3)
    assert all(k.y < floor for k in page.keys if k.entry.part != "censored")


@pytest.mark.parametrize("name", LINES)
def test_the_names_stand_at_the_lines_on_request(name):
    page = LINES[name]().legend("lines")._layout_of()
    assert faults(page) == []
    assert samples(page) == set()
    floor = min((p.bottom for p in page.plots), default=0)
    names = {"Ill", "Well"} if name == "sankey" else {"Drug", "Placebo"}
    assert {
        plain(t.line) for t in page.texts if t.part == "legend" and t.y > floor
    } >= names


def signs(plot):
    """The symbols that are really drawn: on the curves, and alone in a key."""
    figure = drawn(plot._layout_of(), plot._looks()).figure
    found = [
        line for line in figure.findobj(lambda a: hasattr(a, "get_marker"))
        if str(line.get_marker()).strip() not in ("None", "none", "")
        and not isinstance(line.get_marker(), int)  # the ticks of an axis
    ]  # fmt: skip
    return {
        "curves": {x.get_marker() for x in found if len(x.get_xdata()) > 1},
        "key": {x.get_marker() for x in found if len(x.get_xdata()) == 1},
    }


@pytest.mark.parametrize("theme", ["clinical", "journal"])
@pytest.mark.parametrize("name", ["survival", "incidence"])
def test_a_censored_subject_is_a_plus(name, theme):
    plot = LINES[name]().theme(theme).censored()
    page = plot._layout_of()
    assert any(k.entry.part == "censored" for k in page.keys)
    assert signs(plot) == {"curves": {"+"}, "key": {"+"}}
    lines = signs(plot.censored(marker="line"))
    assert lines == {"curves": {"|"}, "key": {"|"}}


def test_the_symbols_of_a_theme_are_not_those_of_the_censored():
    """A theme for a whole study has symbols for the points of other figures."""

    class House:
        markers = ("circle", "square")

    plot = LINES["survival"]().theme(House())
    assert signs(plot) == {"curves": {"+"}, "key": {"+"}}
    assert signs(plot.censored(marker="line"))["curves"] == {"|"}
    assert signs(plot.group("Drug", marker="circle"))["curves"] == {"+", "o"}


def words_of(page, part="legend"):
    return sorted(plain(t.line) for t in page.texts if t.part == part)


def test_survival_curves_beside_each_other_share_one_legend():
    one = LINES["survival"]().add_stats(visible=False)
    made = ts.plot.combine([one, one])._arranged(720.0, None)
    page, placed = made
    assert words_of(page) == ["Drug", "Placebo"]
    for figure in placed:
        assert not {"Drug", "Placebo"} & {*words_of(figure.page)}
        assert "Censored" in {plain(t.line) for t in figure.page.texts}


def test_a_survival_curve_and_other_curves_share_one_legend():
    one = LINES["survival"]().add_stats(visible=False)
    page, _ = ts.plot.combine([one, LINES["means"]()])._arranged(720.0, None)
    assert words_of(page) == ["Drug", "Placebo"]


def test_what_the_names_at_the_lines_cannot_have_is_said():
    for name, words, says in (
        ("own", {"title": "A"}, "no title"),
        ("own", {"ncols": 1}, "no columns"),
        ("sankey", {"title": "A"}, "no title"),
    ):
        with pytest.warns(ts.SummaryWarning, match=says):
            LINES[name]().legend("lines", **words)._layout_of()
    beside = LINES["survival"]().legend("lines", title="Arm")._layout_of()  # no warning
    assert "Arm" in {plain(t.line) for t in beside.texts}  # above the results


@pytest.mark.parametrize("where", ["figure", "line"])
def test_a_label_of_the_group_column_is_the_title_of_the_legend(where):
    first = {"by": "arm"} if where == "figure" else {}
    then = {"by": "arm"} if where == "line" else {}
    words = {"x": "week", "labels": {"arm": "Treatment"}}
    plot = ts.plot.Figure(APART[APART["id"] == 0], **words, **first)
    assert "Treatment" in words_of(plot.add_line(y="value", **then)._layout_of())
