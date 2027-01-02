"""No text is cut or covered, whatever the size, the names and the methods."""

from __future__ import annotations

import re
import warnings

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts
from random_figures import SIZES, WIDTHS, random_figure

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary.plot._layout import meets
from tabsummary.plot._measure import Font, Run, settings, width
from tabsummary.plot._paint import drawn

ASKED = re.compile(r"(width|height)=([\d.]+)")
PEOPLE = pd.DataFrame(
    {
        "months": [m + a for a in (0, 0.5) for m in range(1, 41)],
        "died": [int(i % 3 > 0) for i in range(80)],
        "arm": ["Chemotherapy"] * 40 + ["New combination"] * 40,
    }
)


@pytest.mark.parametrize("part", range(8))
def test_random_figures_have_whole_texts_or_name_a_size_that_does(part):
    whole = 0
    for seed in range(1000 * part, 1000 * part + 25):
        plot, says = random_figure(seed)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                page = plot._layout_of()
                whole += 1
            except InputError as error:
                if "Give one of them another corner" in str(error):
                    continue
                size = {k: float(v) for k, v in ASKED.findall(str(error))}
                assert size, f"{seed}: {error}"
                page = plot.layout(**size)._layout_of()
        assert faults(page) == [], (seed, says)
    assert whole >= 8


@pytest.mark.parametrize("fontsize", SIZES)
@pytest.mark.parametrize("width", WIDTHS)
def test_the_usual_figure_fits_every_size(width, fontsize):
    plot = (
        ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
        .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy")
        .add_refline(x=12, label="Primary analysis")
    )
    plot = plot.font(fontsize=fontsize).layout(width=width)
    if (width, fontsize) == (3.5, 12):  # four columns of results at 12 points
        with pytest.raises(InputError, match=r"\.layout\(width=4\.2\)"):
            plot._layout_of()
        return
    page = plot._layout_of()
    assert page.width == pytest.approx(72 * width) and faults(page) == []
    said = " ".join(texts(page))
    for word in ("Chemotherapy", "Hazard ratio", "Primary analysis", "at risk"):
        assert word in said


@pytest.mark.parametrize("seed", [3, 11, 29, 47])
def test_the_letters_of_matplotlib_are_as_wide_as_measured(seed):
    """All checks above trust our own measure, so here is the one of matplotlib."""
    plot = random_figure(seed)[0].layout(width=14, height="auto")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        page = plot._layout_of()
    with settings(plot._looks().base().names):
        figure = drawn(page, plot._looks()).figure
        figure.set_dpi(600)
        figure.draw_without_rendering()
        pen = figure.canvas.get_renderer()
        boxes = [
            t.get_window_extent(pen).transformed(figure.transFigure.inverted())
            for t in figure.texts
        ]
    runs = [(t, run) for t in page.texts for run in t.line]
    assert len(runs) == len(boxes) > 10
    for (text, run), box in zip(runs, boxes, strict=True):
        if len(text.line) > 1 or text.rotation:
            continue
        ours = text.corners
        wide = (ours[1, 0] - ours[0, 0]) / page.width
        assert box.width == pytest.approx(wide, abs=1.5 / page.width), run.text
        assert box.y1 * page.height <= ours[2, 1] + 1.0, run.text
        assert box.y0 * page.height >= ours[0, 1] - 1.0, run.text


@pytest.mark.parametrize("text", ["Hazard ratio", " 5 $ and 6 $", "(95% CI) "])
def test_a_text_is_as_wide_as_its_line(text):
    for font in (Font(9), Font(9, bold=True), Font(9, italic=True)):
        run = Run(text, bold=font.bold, italic=font.italic)
        assert width(text, font) == pytest.approx(width((run,), font))


@pytest.mark.parametrize("math", [True, False])
def test_a_dollar_is_measured_whatever_the_user_set(math):
    import matplotlib as mpl

    font = Font(100)
    with mpl.rc_context({"text.parse_math": math}):
        both = width(f"$x{math}$", font)
    assert both == pytest.approx(
        width(f"x{math}", font) + 2 * width("$", font), rel=0.02
    )


def test_ticks_turn_only_when_they_must():
    def turned(width: float) -> set[float]:
        visits = [f"Follow-up {i}" for i in range(1, 9)]
        data = pd.DataFrame({"visit": visits, "y": range(8)})
        plot = ts.plot.Figure(data, x="visit", levels={"visit": visits})
        page = plot.add_line(y="y").layout(width=width)._layout_of()
        assert faults(page) == []
        assert [t for t in texts(page, "tick_labels") if "Follow" in t]
        return {t.rotation for t in page.texts if t.part == "tick_labels"}

    assert turned(9) == {0.0}
    assert max(turned(2.6)) > 0


def test_a_late_note_gets_its_room():
    """A note that depends on the ticks comes after they are chosen."""
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    cut = plot.x_axis(limits=(0, 20)).layout(width=3.5, height=5)
    page = cut._layout_of()
    assert faults(page) == [] and len(page.notes) > len(plot.notes)
    for note in page.notes:
        assert note.split()[-1] in " ".join(texts(page, "add_footnote"))


def test_a_rotation_without_room_names_the_width():
    """It was drawn with the numbers on each other."""
    data = PEOPLE.assign(days=PEOPLE["months"] * 5000)
    plot = ts.plot.survival(data, time="days", event={"died": 1}).layout(width=3)
    assert faults(plot._layout_of()) == []
    with pytest.raises(InputError, match=r"no room at this rotation.*width="):
        plot.x_axis(rotation=0, ticks="every 25000")._layout_of()
    assert faults(plot.x_axis(rotation=45)._layout_of()) == []


@pytest.mark.parametrize("angle", [-90, -45, 30, 90])
def test_turned_dates_have_room_for_month_and_year(angle):
    days = pd.date_range("2024-01-01", periods=9, freq="MS")
    data = pd.DataFrame({"day": days, "y": range(9)})
    plot = ts.plot.Figure(data, x="day").add_line(y="y").x_axis(rotation=angle)
    page = plot._layout_of()
    assert "Jan 2024" in texts(page, "tick_labels") and faults(page) == []


def test_a_legend_at_the_side_ends_above_the_notes():
    data = pd.DataFrame(
        [
            {"x": x, "y": x, "arm": f"Group {i}", "sex": s}
            for x in (1, 2) for i in range(12) for s in ("Women", "Men")
        ]
    )  # fmt: skip
    plot = ts.plot.Figure(data, x="x", by="arm", panels="sex").add_line(y="y")
    plot = plot.legend("left").add_footnote("A note.")
    assert faults(plot._layout_of()) == []
    with pytest.raises(InputError, match="legend is higher") as error:
        plot.layout(height=2.4)._layout_of()
    size = float(ASKED.findall(str(error.value))[0][1])
    assert faults(plot.layout(height=size)._layout_of()) == []


def test_panels_have_equal_axes_and_lie_in_line():
    data = pd.concat([PEOPLE.assign(sex=s) for s in ("Women", "Men", "Unknown")])
    plot = ts.plot.survival(data, time="months", event={"died": 1}, panels="sex")
    plots = plot.layout(columns=2)._layout_of().plots
    assert [(p.row, p.column) for p in plots] == [(0, 0), (0, 1), (1, 0)]
    assert plots[0].bottom == plots[1].bottom and plots[0].left == plots[2].left
    assert len({round(p.wide, 3) for p in plots}) == 1
    assert len({(p.x.scale.low, p.x.scale.high) for p in plots}) == 1


def test_columns_need_panels_that_can_stand_beside_each_other():
    people = pd.DataFrame({"arm": [*"AABB"], "day": [1, 2, 3, 4], "id": [1, 2, 3, 4]})
    flow = ts.plot.flow(people, id="id", by="arm")
    one = ts.plot.Figure(people, x="day").add_points(y="id")
    many = {k: {"value": "id", "day": "day"} for k in ("One", "Two")}
    profile = ts.plot.profile(people.assign(s=1), 1, id="s", panels=many)
    for plot in (flow, one, profile):
        with pytest.raises(InputError, match=r"layout\(\): columns= .* beside"):
            plot.layout(columns=2)
        assert plot.layout(width=5, columns=1)


# ---- the table of the results


def test_without_groups_each_panel_has_one_row():
    """It was the name of the panel, and below it a row "All"."""
    data = PEOPLE.assign(sex=["Women", "Men"] * 40)
    more = {"time": "months", "event": {"died": 1}, "panels": "sex"}
    page = ts.plot.survival(data, **more)._layout_of()
    names = texts(page, "legend")
    assert names.count("Women") == names.count("Men") == 1 and "All" not in names
    assert faults(page) == []
    both = texts(ts.plot.survival(data, by="arm", **more)._layout_of(), "legend")
    assert both.count("Chemotherapy") == 2 and both.count("Women") == 1


def test_statistics_in_a_corner_stand_below_each_other():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1})
    page = plot.add_stats("events", {"median": "Median time"}, loc="upper right")
    found = {}
    for text in page._layout_of().texts:
        if text.part == "add_stats":
            found.setdefault(round(text.y), []).append(
                "".join(r.text for r in text.line)
            )
    assert [v[0] for _, v in sorted(found.items())] == ["Median time", "Events / N"]
    assert all(len(v) == 2 for v in found.values())
    assert "All" not in texts(page._layout_of(), "add_stats")


def test_results_stay_when_a_line_is_hidden():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    bare = plot.lines(visible=False, group="Chemotherapy")
    assert "Chemotherapy" in texts(bare._layout_of(), "legend")
    gone = plot.group("Chemotherapy", visible=False)
    assert "Chemotherapy" not in texts(gone._layout_of(), "legend")


def test_a_table_too_wide_for_the_side_stands_below():
    """It was an error, though the same table has room below the plot."""
    names = {"Chemotherapy": "Chemotherapy, 3 cycles", "New combination": "New drugs"}
    data = PEOPLE.assign(arm=PEOPLE["arm"].map(names))
    plot = ts.plot.survival(
        data, time="months", event={"died": 1}, by="arm"
    ).add_comparison("hazard ratio (ci)", "p-value", reference="New drugs")
    with pytest.warns(SummaryWarning, match="the legend stands below it"):
        page = plot.legend("right").layout(width=5)._layout_of()
    assert faults(page) == [] and "New drugs" in texts(page, "legend")


def test_a_symbol_below_the_table_stands_below_its_symbols():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    page = plot.legend("bottom").add_refline(y=5).add_refline(y=95)._layout_of()
    first = {t.line[0].text: t.x for t in page.texts if t.part == "legend"}
    assert first["Censored"] == pytest.approx(first["Chemotherapy"])
    assert len({round(k.x + k.size / 2, 3) for k in page.keys}) == 1


@pytest.mark.parametrize("loc", [None, "upper right", "right", "bottom", "top"])
def test_the_border_of_a_legend_holds_all_of_it_and_nothing_else(loc):
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    before = plot.legend(loc or "bottom")._layout_of()
    page = plot.legend(loc, border=True)._layout_of()
    small, box = sorted(
        (b for b in page.boxes if b.look.get("edgecolor")), key=lambda b: b.w
    )
    (word,), (sign,) = [t for t in page.texts if t.part == "censored"], [
        k for k in page.keys if k.part == "censored"]  # fmt: skip
    assert small.x < sign.x < word.x, "the censored have a legend of their own"
    assert word.corners[:, 0].max() < small.x + small.w
    assert (
        small.y
        < word.corners[:, 1].min()
        < word.corners[:, 1].max()
        < (small.y + small.h)
    )
    assert not [b for b in before.boxes if b.look.get("edgecolor")], "off by default"
    assert faults(page) == []
    inside = [t for t in page.texts if t.part in ("legend", "add_stats")]
    if loc == "upper right":  # the results stay below the plot
        inside = [t for t in inside if t.y > page.plots[0].bottom]
    assert len(inside) >= 2
    for t in inside:
        assert box.x <= t.corners[:, 0].min() and (
            t.corners[:, 0].max() <= box.x + box.w
        )
        assert box.y <= t.corners[:, 1].min() and (
            t.corners[:, 1].max() <= box.y + box.h
        )
    low, high = np.array([box.x, box.y]), np.array([box.x + box.w, box.y + box.h])
    frame = np.array([low, (high[0], low[1]), high, (low[0], high[1])])
    assert not any(meets(frame, t.corners) for t in page.texts if t not in inside)


def test_a_border_has_no_place_at_the_lines():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    apart = pd.DataFrame({"week": [0, 8] * 2, "y": [1, 2, 8, 9], "arm": [*"AABB"]})
    lines = ts.plot.Figure(apart, x="week", by="arm").add_line(y="y")
    with pytest.warns(SummaryWarning, match="names at the lines have no border"):
        lines.legend("lines", border=True)._layout_of()
    with pytest.raises(InputError, match="border= is True or False, not 'gray'"):
        plot.legend(border="gray")
    with pytest.raises(InputError, match="Write border="):
        plot.legend(frameon=True)


def test_the_title_stands_before_a_row_of_names_and_above_a_column():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    plot = plot.add_stats(visible=False)

    def places(title="Treatment", **said):
        page = plot.legend(title=title, **said)._layout_of()
        assert faults(page) == []
        at = {"".join(r.text for r in t.line): t for t in page.texts
              if t.part == "legend"}  # fmt: skip
        return at, min(k.x for k in page.keys if k.entry.group)

    for loc in ("bottom", "top"):
        at, first = places(loc=loc)
        assert at["Treatment"].y == pytest.approx(at["Chemotherapy"].y)
        assert at["Treatment"].corners[:, 0].max() < first
    for said in ({"loc": "right"}, {"loc": "bottom", "ncols": 1}):
        at, first = places(**said)
        assert at["Treatment"].y > at["Chemotherapy"].y + 5
        assert at["Treatment"].x == pytest.approx(first)
    at, _ = places(title="Treatment at the start of the study, " * 4, loc="bottom")
    assert max(t.corners[:, 0].max() for t in at.values()) < 7.2 * 72
    at, _ = places(title="Two\nlines", loc="bottom")
    assert at["Two"].y > at["lines"].y > at["Chemotherapy"].y


def test_the_word_censored_has_its_own_border():
    plot = ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
    plot = plot.legend("upper right")

    def borders(plot):
        page = plot._layout_of()
        (word,) = [t for t in page.texts if t.part == "censored"]
        around = [
            b.x < word.x < b.x + b.w and b.y < word.y < b.y + b.h
            for b in page.boxes if b.look.get("edgecolor")
        ]  # fmt: skip
        return "censored" if around == [True] else "legend" if around == [False] else (
            len(around)
        )  # fmt: skip

    assert borders(plot) == 0
    assert borders(plot.censored(border=True)) == "censored"
    assert borders(plot.legend(border=True)) == 2, "it does as the legend"
    assert borders(plot.legend(border=True).censored(border=False)) == "legend"
    with pytest.warns(SummaryWarning, match="without a border of its own"):
        plot.censored(border=True).add_refline(y=5).add_refline(y=95)._layout_of()
    with pytest.raises(InputError, match="border= is True or False, not 'gray'"):
        plot.censored(border="gray")
    with pytest.raises(InputError, match="without group= and panel="):
        plot.censored(border=True, group="Chemotherapy")
