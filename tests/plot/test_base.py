"""What all figures share: saving, words, marks, colors, and what they leave alone."""

from __future__ import annotations

import io
import re
import subprocess
import sys
from typing import Any

import matplotlib as mpl
import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from patients import best, people, response
from PIL import Image
from reading import check_readable, texts, words

import tabular_summary as ts
from tabular_summary import InputError, SummaryError
from tabular_summary.plot import _axes, _colors, _read
from tabular_summary.plot._base import (
    PAD,
    SMALL,
    Draft,
    Entry,
    risk_rows,
    settings,
    spread,
    wide,
)

SUBJECTS = people()
BEST = best(SUBJECTS)
RESPONSE = response(BEST)


def waterfall(**more):
    return ts.subject_data(SUBJECTS, id="id", by="arm").plot.waterfall(
        BEST, "change", color={"data": RESPONSE, "value": "resp"}, **more
    )


# ---- files


def test_saves_all_kinds_of_files(tmp_path):
    plot = waterfall()
    starts = {"png": b"\x89PNG", "pdf": b"%PDF", "svg": b"<?xml", "html": b"<!doctype"}
    for kind, start in starts.items():
        path = plot.save(tmp_path / f"figure.{kind}")
        assert path.read_bytes().startswith(start)
    with pytest.raises(InputError, match="must end in"):
        plot.save(tmp_path / "figure.docx")


def test_same_figure_gives_same_file(tmp_path):
    for kind in ("svg", "pdf", "png"):
        a = waterfall().save(tmp_path / f"a.{kind}").read_bytes()
        assert a == waterfall().save(tmp_path / f"b.{kind}").read_bytes()


def test_mouse_text_on_every_bar(tmp_path):
    html = waterfall().save(tmp_path / "a.html").read_text()
    tips = re.findall(r'<g id="tip-\d+"><title>([^<]+)</title>', html)
    assert len(tips) == BEST["change"].notna().sum() == 26
    assert "P01: 138, PD" in tips
    assert "<script" not in html


def test_pages_go_to_several_pictures_or_one_pdf(tmp_path):
    plot = waterfall(per_page=10)
    plot.save(tmp_path / "a.png")
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "a_1.png", "a_2.png", "a_3.png",
    ]  # fmt: skip
    text = plot.save(tmp_path / "a.pdf").read_bytes()
    assert len(re.findall(rb"/Type /Page\b", text)) == 3


def test_notes_are_in_the_file_and_can_be_left_out(tmp_path):
    plot = waterfall()
    note = "4 of 30 subjects are not shown"
    assert note in " ".join(plot.notes)
    assert note in plot.save(tmp_path / "a.svg").read_text()
    assert note not in plot.save(tmp_path / "b.svg", notes=False).read_text()
    # The page grows by the notes. The plot keeps its size.
    plot.save(tmp_path / "a.png", dpi=100)
    plot.save(tmp_path / "b.png", dpi=100, notes=False)
    with Image.open(tmp_path / "a.png") as a, Image.open(tmp_path / "b.png") as b:
        with_notes, without = a.size, b.size
    assert with_notes[0] == without[0]
    assert with_notes[1] > without[1]


def test_a_report_takes_the_figure(tmp_path):
    tr = pytest.importorskip("tabular_report")
    report = tr.figure(waterfall(per_page=20)).title("Best change")
    report.save(tmp_path / "a.pdf")
    pdfplumber = pytest.importorskip("pdfplumber")
    with pdfplumber.open(tmp_path / "a.pdf") as pdf:
        assert len(pdf.pages) == 2
        assert "4 of 30 subjects are not shown" in pdf.pages[0].extract_text()


def test_shows_itself_in_a_notebook():
    plot = waterfall()
    picture = Image.open(io.BytesIO(plot._repr_png_()))
    assert picture.size[0] == round(7.2 * 192)
    assert 'alt="Waterfall plot of change, 26 subjects"' in plot._repr_html_()


# ---- it leaves everything alone


def test_matplotlib_keeps_its_settings(tmp_path):
    with mpl.rc_context({"font.size": 23, "axes.spines.top": True, "savefig.dpi": 33}):
        before = dict(mpl.rcParams)
        plot = waterfall()
        plot.save(tmp_path / "a.png")
        assert dict(mpl.rcParams) == before
        sizes = {round(t.get_fontsize(), 1) for t in plot.axes.texts}
        assert 23 not in sizes


def test_import_does_not_load_matplotlib_or_open_a_window():
    code = (
        "import sys, tabular_summary as ts; "
        "assert 'matplotlib' not in sys.modules; import pandas as pd; "
        "ts.plot.waterfall(pd.DataFrame({'a': [1, 2]}), 'a'); "
        "assert 'matplotlib' in sys.modules; "
        "assert 'matplotlib.pyplot' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_axes_can_be_changed_afterwards():
    plot = waterfall()
    plot.axes.set_ylabel("My words")
    assert "My words" in words(plot.pages[0])


# ---- the drawing is compared with the count


def test_stops_if_less_is_drawn_than_counted():
    draft = Draft("test", {})
    (ax,) = draft.page()
    draft.points(ax, "events", [1, 2, np.nan], [1, 1, 1], {"marker": "o"})
    draft.count("events", 3)
    with pytest.raises(SummaryError, match="3 of 'events' were counted, but 2 are"):
        draft.finish([])


def test_symbols_beyond_a_shorter_axis_are_counted():
    plot = ts.subject_data(SUBJECTS, id="id").plot.swimmer(
        "days", time_unit="days", x_axis={"max": 300}, marks={"Death": {"day": "died"}}
    )
    late = int((SUBJECTS["died"] > 300).sum())
    assert late > 1
    assert (
        f"Death: {late} symbols outside the axis range not shown." in plot.notes
    )


# ---- words


@pytest.mark.parametrize(
    ("said", "text"),
    [
        ({"colours": {}}, "Did you mean 'colors'"),
        ({"x_lines": [3]}, "has no meaning in this figure"),
        ({"size": 7}, "write width and height in inches"),
        ({"size": (1.0, 1.0)}, "too small"),
        ({"legend": "middle"}, "legend"),
        ({"colors": {"XX": "red"}}, "XX"),
        ({"colors": {"PR": "no color"}}, "no color"),
        ({"y_axis": {"maximum": 3}}, "max"),
        ({"y_axis": {"scale": "log"}}, "above 0"),
        ({"decimal_mark": ";"}, "decimal_mark"),
        ({"y_lines": {500: "far"}, "y_axis": {"max": 100}}, "beyond the axis"),
    ],
)
def test_errors_say_what_to_write(said, text):
    with pytest.raises(InputError, match=text):
        waterfall(**said)._repr_png_()


def test_help_shows_all_words():
    import inspect

    shown = inspect.signature(ts.plot.waterfall).parameters
    assert {"y_axis", "colors", "marks", "legend", "size", "pair"} <= set(shown)
    assert "numbers_below" not in shown
    assert "Decimal separator" in ts.plot.waterfall.__doc__


def test_subject_plots_know_all_figures():
    plots = ts.subject_data(SUBJECTS, id="id").plot
    assert {"waterfall", "swimmer", "spider", "survival"} <= set(dir(plots))
    with pytest.raises(AttributeError, match="Did you mean 'waterfall'"):
        plots.waterfal  # noqa: B018


def test_decimal_comma():
    plot = waterfall(decimal_mark=",", y_axis={"ticks": [-50, 0, 2.5, 100]})
    assert "2,5" in words(plot.pages[0])


@pytest.mark.parametrize("place", ["top", "bottom", "right", False])
def test_legend_has_its_own_space(place):
    plot = waterfall(legend=place)
    check_readable(plot)
    page = plot.pages[0]
    text = [t for t in page.texts if t.get_text().startswith("PR (")]
    assert len(text) == (0 if place is False else 1)
    if text:
        ax = plot.axes.get_window_extent()
        assert not ax.overlaps(text[0].get_window_extent())


@pytest.mark.parametrize("place", ["top", "bottom"])
def test_legend_stands_in_the_middle_of_the_plot(place):
    lung = pd.DataFrame({"t": [1, 2, 3, 4] * 2, "d": 1, "g": ["a"] * 4 + ["b"] * 4})
    figure = ts.plot.survival(lung, time="t", event={"d": 1}, by="g", legend=place)
    (page,) = figure.pages
    found = {t.get_text().replace("\xa0", " "): t for t in texts(page)}
    key, *_ = (one for one in page.findobj(Line2D) if one.axes is None)
    left = key.get_window_extent().x0
    right = found["Median (95% CI)"].get_window_extent().x1
    box = page.axes[0].get_window_extent()
    assert (left + right) / 2 == pytest.approx((box.x0 + box.x1) / 2, abs=2)


@pytest.mark.parametrize("place", ["top", "bottom"])
def test_legend_of_a_figure_without_axes_is_not_cut(place):
    with settings():
        draft = Draft("test", {"legend": place})
        (ax,) = draft.page([""])
        ax.set_axis_off()
        look = {"facecolor": "red", "edgecolor": "black"}
        draft.legend([Entry("First", "bar", look), Entry("Second", "bar", look)])
        plot = draft.finish([], "Test")
    check_readable(plot)
    page = plot.pages[0]
    boxes = [p for p in page.findobj(Rectangle) if p.get_facecolor()[:3] == (1, 0, 0)]
    assert len(boxes) == 2
    assert min(p.get_window_extent().x0 for p in boxes) * 72 / page.dpi >= PAD - 0.5


# ---- axes


@pytest.mark.parametrize(
    ("said", "ticks"),
    [
        ("every 3", [0, 3, 6, 9, 12]),
        ("0 to 12 by 6", [0, 6, 12]),
        ("0, 2 to 6 by 2, 11", [0, 2, 4, 6, 11]),
        ([0, 5, 10], [0, 5, 10]),
        ({0: "Start", 12: "End"}, [0, 12]),
        ({"Start": 0, "End": 12}, [0, 12]),
    ],
)
def test_ticks_as_the_user_writes_them(said, ticks):
    found, texts = _axes.ticks_of(said, 0, 12, "x_axis")
    assert list(found) == ticks
    assert texts is None or list(texts) == ["Start", "End"]


def test_log_ticks_are_never_too_few():
    for low, high in ((0.8, 1.3), (0.2, 3), (0.01, 100), (3, 4)):
        found = _axes.log_ticks(low, high)
        assert len(found) >= 2
        assert all(low * 0.999 <= v <= high * 1.001 for v in found)


def test_the_only_block_of_a_legend_shows_a_title_that_the_user_wrote():
    data = pd.DataFrame({"id": [1, 2], "arm": ["A", "B"], "weeks": [3, 5]})
    words_ = {"bars": "weeks", "id": "id", "color": "arm"}
    assert "arm" not in words(ts.plot.swimmer(data, **words_).figure)
    plot = ts.plot.swimmer(data, **words_, labels={"arm": "Treatment group"})
    assert "Treatment group" in words(plot.figure)
    check_readable(plot)
    people_ = ts.subject_data(data, id="id", labels={"arm": "Treatment group"})
    plot = people_.plot.swimmer("weeks", color="arm")
    assert "Treatment group" in words(plot.figure)


# ---- colors


def test_first_colors_differ_in_grey():
    def grey(color):
        r, g, b = mpl.colors.to_rgb(color)
        return 0.2126 * r**2.2 + 0.7152 * g**2.2 + 0.0722 * b**2.2

    for colors in (_colors.FILLS[:5], [*_colors.RESPONSES.values()]):
        light = sorted(116 * grey(c) ** (1 / 3) for c in colors)
        assert min(np.diff(light)) > 8


def test_groups_differ_without_color():
    looks = _colors.styles([str(i) for i in range(8)], None).values()
    assert len({(s.dash, s.point) for s in looks}) == 8


def in_the_dark(color: Any) -> str:
    """As our website shows it in dark mode: ``invert(1) hue-rotate(180deg)``."""
    turn = np.array(
        [[-0.574, 1.43, 0.144], [0.426, 0.43, 0.144], [0.426, 1.43, -0.856]]
    )
    return mpl.colors.to_hex(np.clip(turn @ (1 - np.array(color[:3])), 0, 1))


def contrast(one: Any, two: Any, turn: Any = lambda c: mpl.colors.to_hex(c)) -> float:
    low, high = sorted(_colors.brightness(turn(c)) for c in (one, two))
    return (high + 0.05) / (low + 0.05)


def hatched() -> dict[str, Any]:
    many = [f"Part {i}" for i in range(20)]
    data = pd.DataFrame({"id": range(200), "a": many * 10, "b": list("xy") * 100})
    data["value"] = np.arange(200.0) - 90
    data["last"] = data["value"] + 5
    return {
        "sunburst": ts.plot.sunburst(data[data.id % 20 < 10], ["a", "b"]),
        "bars": ts.plot.bars(data[data.id % 20 < 10], "b", by="a", id="id"),
        "boxplot": ts.plot.boxplot(data[data.id % 20 < 8], "value", by="a", id="id"),
        "swimmer": ts.plot.swimmer(
            data.assign(weeks=data.id + 1).head(20), "weeks", color="a", id="id"
        ),
    }


@pytest.mark.parametrize("name", ["sunburst", "bars", "boxplot", "swimmer"])
def test_a_pattern_can_be_seen_on_its_color_also_in_dark_mode(name: str) -> None:
    from matplotlib.patches import Patch

    page = hatched()[name].figure
    page.canvas.draw()  # the legend is made when the page is drawn
    found = [p for p in page.findobj(Patch) if p.get_hatch()]
    assert len({mpl.colors.to_hex(p.get_facecolor()) for p in found}) >= 3
    for patch in found:
        fill, line = patch.get_facecolor(), patch._hatch_color
        line = patch.get_edgecolor() if isinstance(line, str) else line
        assert contrast(fill, line) > 2.5
        assert contrast(fill, line, in_the_dark) > 2


# ---- numbers at risk


class Curve:
    time = np.array([0.0, 2, 4, 5, 9])
    at_risk = np.array([5.0, 5, 4, 2, 1])
    events = np.array([0.0, 1, 1, 0, 1])
    censored = np.array([0.0, 0, 1, 1, 0])


def test_numbers_at_risk_stand_under_their_marks():
    draft = Draft("test", {})
    (ax,) = draft.page()
    ticks = draft.axis(ax, "x", 0, 9, "Months", unit="months", ends="data")
    draft.axis(ax, "y", 0, 100, "Share")
    risk_rows(ax, {"A": Curve()}, ticks, ["at risk", "events", "censored"])
    plot = draft.finish([])
    assert ticks == [0, 2, 4, 6, 8]
    rows: dict[float, list[tuple[float, str]]] = {}
    check_readable(plot)
    for t in ax.texts:
        box = t.get_window_extent()
        rows.setdefault(round(box.y0), []).append((box.x0, t.get_text()))
    found = [[text for _, text in sorted(r)] for _, r in sorted(rows.items())][::-1]
    assert found == [
        ["Number at risk"], ["A", "5", "5", "4", "1", "1"],
        ["Cumulative events"], ["A", "0", "1", "2", "2", "2"],
        ["Cumulative censored"], ["A", "0", "0", "1", "2", "2"],
    ]  # fmt: skip


# ---- odd data


def test_numbers_come_back_in_the_library_of_the_user():
    frame = pl.from_pandas(BEST)
    assert isinstance(ts.plot.waterfall(frame, "change", id="id").numbers, pl.DataFrame)
    assert isinstance(ts.plot.waterfall(BEST, "change", id="id").numbers, pd.DataFrame)


def test_a_text_is_as_wide_as_it_was_measured():
    """If not, a long note runs off the page. Low resolution is the hard case."""
    from matplotlib.figure import Figure

    text = "The log method has no interval when a count is 0. " * 2
    with settings():
        drawn = Figure(dpi=60).text(0, 0, text.strip(), size=SMALL)
        width = drawn.get_window_extent().width * 72 / 60
    assert width == pytest.approx(wide(text.strip(), size=SMALL), rel=0.02)


def test_a_short_bracket_stays_on_one_line():
    from tabular_summary.plot import _base

    text = "Change of the blood pressure (mmHg), mean (95% CI)"
    for room in range(60, 260, 5):
        lines = _base.wrapped(text, room, 8)
        assert " ".join(lines) == text
        assert sum("(95% CI)" in line for line in lines) == 1
        lines = _base.wrapped("Difference to Placebo (percentage points)", room, 8)
        assert room < 80 or lines[-1] != "points)"
    # Where even the bracket has no room, it breaks.
    assert _base.wrapped("(95% CI)", 25, 8) == ["(95%", "CI)"]


def test_texts_of_near_lines_do_not_cover_each_other() -> None:
    data = pd.DataFrame({"new": [9.0, 14, 20, 31, 28], "old": [12.0, 12, 21, 27, 30]})
    near = {0: "No change", 1: "One point better", -1: "One point worse"}
    check_readable(ts.plot.ecdf(data.assign(d=data["new"] - 20), "d", x_lines=near))
    found = ts.plot.bland_altman(data, "new", "old").numbers.set_index("what")
    limit = float(found.loc["upper limit", "difference"])
    allowed = {limit + 0.2: "Largest allowed difference"}
    check_readable(ts.plot.bland_altman(data, "new", "old", y_lines=allowed))


def test_spread_moves_texts_only_as_far_as_needed() -> None:
    assert spread([10, 50], [10, 10]) == [10, 50]
    assert spread([12, 8], [10, 10]) == [15, 5]
    assert spread([0, 0, 0, 40], [10, 10, 10, 10]) == [-10, 0, 10, 40]


def test_a_line_of_the_user_lies_in_front_of_the_bars() -> None:
    data = pd.DataFrame({"x": np.arange(40.0)})
    plot = ts.plot.histogram(data, "x", x_lines=[20])
    line = next(v for v in plot.axes.lines if list(v.get_xdata()) == [20, 20])
    assert line.get_zorder() > max(b.get_zorder() for b in plot.axes.patches)


@pytest.mark.parametrize(
    ("label", "want"),
    [
        ("Highest Grade", "highest grade"),
        ("Alanine Aminotransferase (U/L)", "alanine aminotransferase (U/L)"),
        ("ECOG at Start", "ECOG at start"),
        ("HbA1c (%)", "HbA1c (%)"),
        ("ALT", "ALT"),
        ("Child-Pugh Class", "Child-Pugh class"),
        ("Body Mass Index (kg/m2)", "body mass index (kg/m2)"),
        ("AVALC", "AVALC"),
    ],
)
def test_a_label_in_a_sentence(label: str, want: str) -> None:
    assert _read.in_text(label) == want


def test_one_dictionary_of_responses_serves_every_figure() -> None:
    five = dict.fromkeys(["CR", "PR", "SD", "PD", "NE"], "#dddddd")
    assert _colors.check_colors(five, ["CR", "PR"]) == five
    with pytest.raises(InputError, match="'NE' is not in this figure"):
        _colors.check_colors({"NE": "#dddddd"}, ["Low", "High"])


@pytest.mark.parametrize("scale", ["linear", "log"])
@pytest.mark.parametrize("which", ["x", "y"])
def test_a_line_never_lies_on_the_axis(which, scale):
    """The lowest line has its own height above the axis, so that it can be seen."""
    table = pd.DataFrame({"a": [20.0, 30, 70], "b": [20.0, 40, 90], "id": [1, 2, 3]})
    more = {f"{which}_axis": {"scale": scale}, f"{which}_lines": {10: "Limit"}}
    ax = ts.plot.scatter(table, "a", "b", id="id", **more).pages[0].axes[0]
    low, high = getattr(ax, f"get_{which}lim")()
    share = (10 - low) / (high - low)
    if scale == "log":
        share = np.log(10 / low) / np.log(high / low)
    assert 0.03 < share < 0.1
    # What the user wrote wins.
    more[f"{which}_axis"]["min"] = 10
    ax = ts.plot.scatter(table, "a", "b", id="id", **more).pages[0].axes[0]
    assert getattr(ax, f"get_{which}lim")()[0] == 10


@pytest.mark.parametrize(
    ("values", "texts"),
    [
        ([0, 1 / 3, 2 / 3, 1], ["0.000", "0.333", "0.667", "1.000"]),
        ([0.00001, 0.00002], ["0.00001", "0.00002"]),
        ([0.123456], ["0.123"]),
        ([0.5, 1.25], ["0.50", "1.25"]),
    ],
)
def test_marks_have_no_more_decimals_than_a_reader_needs(values, texts):
    assert _axes.tick_texts(values) == texts


def test_a_pdf_file_holds_truetype_letters(tmp_path):
    """Type 3 letters are refused by many who receive a submission."""
    import matplotlib as mpl

    plot = ts.plot.bars(pd.DataFrame({"a": ["x", "y"]}), "a")
    before = mpl.rcParams["pdf.fonttype"]
    assert before == 3  # the default of matplotlib, or this test shows nothing
    plot.save(tmp_path / "ours.pdf")
    plot.figure.savefig(tmp_path / "theirs.pdf")
    for name in ("ours", "theirs"):
        text = (tmp_path / f"{name}.pdf").read_bytes()
        assert b"/FontFile2" in text and b"/Type3" not in text
    assert mpl.rcParams["pdf.fonttype"] == before
