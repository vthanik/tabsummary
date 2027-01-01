"""What all figures share: files, colors, labels, ticks, and what they leave alone."""

from __future__ import annotations

import io
import subprocess
import sys

import matplotlib as mpl
import numpy as np
import pandas as pd
import polars as pl
import pytest
from PIL import Image

import tabsummary as ts
from tabsummary._abbreviations import of_figure
from tabsummary.plot import _axes, _colors, _read
from tabsummary.plot._base import spread
from tabsummary.plot._read import time_label
from tabsummary.plot._visits import times_in

DATA = pd.DataFrame(
    {
        "id": range(1, 7),
        "arm": list("ABABAB"),
        "change": [-60, -20, 5, 30, -10, 12.0],
        "best": ["PR", "SD", "SD", "PD", "SD", "NE"],
    }
)


def sample():
    return ts.plot.waterfall(DATA, "change", id="id", by="arm")


def test_same_figure_gives_same_file(tmp_path):
    for kind in ("svg", "pdf", "png"):
        one, two = (tmp_path / f"{name}.{kind}" for name in "ab")
        sample().save(one)
        sample().save(two)
        assert one.read_bytes() == two.read_bytes()


def test_shows_itself_in_a_notebook():
    plot = sample()
    picture = Image.open(io.BytesIO(plot._repr_png_()))
    assert picture.size[0] == pytest.approx(7.2 * 192, abs=1)
    assert 'alt="Waterfall plot of change, 6 subjects"' in plot._repr_html_()


def test_import_does_not_load_matplotlib_or_open_a_window():
    code = (
        "import sys, tabsummary as ts; "
        "assert 'matplotlib' not in sys.modules; import pandas as pd; "
        "ts.plot.missing(pd.DataFrame({'a': [1, 2, None]}), ['a']); "
        "assert 'matplotlib' in sys.modules; "
        "assert 'matplotlib.pyplot' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_log_ticks_are_never_too_few():
    for low, high in ((0.8, 1.3), (0.2, 3), (0.01, 100), (3, 4)):
        found = _axes.log_ticks(low, high)
        assert len(found) >= 2
        assert all(low * 0.999 <= v <= high * 1.001 for v in found)


def test_first_colors_differ_in_grey():
    def grey(color):
        r, g, b = mpl.colors.to_rgb(color)
        return 0.2126 * r**2.2 + 0.7152 * g**2.2 + 0.0722 * b**2.2

    for colors in (_colors.FILLS[:5], [*_colors.RESPONSES.values()]):
        light = sorted(116 * grey(c) ** (1 / 3) for c in colors)
        assert min(np.diff(light)) > 8


def test_groups_differ_without_color():
    looks = _colors.styles([str(i) for i in range(8)]).values()
    assert len({s.point for s in looks}) == 8


def test_numbers_come_back_in_the_library_of_the_user():
    for data, kind in ((pl.from_pandas(DATA), pl.DataFrame), (DATA, pd.DataFrame)):
        assert isinstance(ts.plot.missing(data, ["change"], id="id").numbers, kind)


def test_spread_moves_texts_only_as_far_as_needed() -> None:
    assert spread([10, 50], [10, 10]) == [10, 50]
    assert spread([12, 8], [10, 10]) == [15, 5]
    assert spread([0, 0, 0, 40], [10, 10, 10, 10]) == [-10, 0, 10, 40]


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


def test_a_line_and_a_bar_of_one_group_have_one_hue() -> None:
    from matplotlib.colors import rgb_to_hsv, to_rgb

    for line, fill in zip(_colors.LINES, _colors.FILLS, strict=False):
        a, b = (rgb_to_hsv(to_rgb(c))[0] for c in (line, fill))
        assert min(abs(a - b), 1 - abs(a - b)) < 0.09, (line, fill)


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


@pytest.mark.parametrize("short", ["SD", "NE"])
def test_a_response_with_the_name_of_a_statistic_is_not_explained(short):
    plot = ts.plot.waterfall(DATA, "change", id="id", color="best")
    drawn = [e.label for e in plot._spec.entries]
    assert any(short in text for text in drawn)
    assert not any("standard" in n or "estimable" in n for n in plot.notes)


def test_a_note_that_defines_it_is_enough():
    line = "Abbreviations: NE, not estimable; SD, standard deviation."
    assert of_figure(["NE", "Mean (SD)"], [line]) == line
    assert of_figure(["NE"], [line]) == "Abbreviation: NE, not estimable."
    assert of_figure(["NE"], ["NE = not enough subjects.", line]) == ""
