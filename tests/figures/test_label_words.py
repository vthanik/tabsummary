"""``.data_labels("n (%)", format=".0f")``: every number against pandas and the tables.

What no test here sees: whether longer labels still look calm. Look at the pictures.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from matplotlib.path import Path as MplPath
from test_every_figure import EVENTS, PEOPLE, events
from test_group_words import EVERY, picture

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._measure import plain

COUNTS = ["bars", "butterfly", "dots", "sankey", "sunburst", "upset", "venn"]
"""Figures of counts, by their name in EVERY."""
N_FIRST = {"sankey", "sunburst", "upset", "venn"}
EIGHT = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
ONE = pd.DataFrame({"id": [0, 2, 4, 1], "term": ["Rash", "Rash", "Rash", "Rash"]})


def half_up(n: int, of: int, digits: str = "0.1") -> str:
    n, of = int(n), int(of)
    share = (Decimal(100 * n) / Decimal(of)).quantize(Decimal(digits), ROUND_HALF_UP)
    return f"{n} ({share})" if 0 < n < of else f"{n} (100)" if n else "0"


def labels(plot: Any) -> list[str]:
    return texts(plot._layout_of(), "data_labels")


def one_of_eight(**more: Any) -> Any:
    """1 of 8 is 12.5%: half up gives 13, and Python's own rounding 12."""
    rows = pd.DataFrame({"id": [0], "term": ["Rash"]})
    people = EIGHT.assign(arm="All")
    return ts.plot.bars(rows, "term", id="id", out_of=people, **more)


@pytest.mark.parametrize("name", COUNTS)
def test_every_word_and_no_text_on_another(name):
    plot = EVERY[name]().data_labels()
    first = "n" if name in N_FIRST else "percent"
    assert labels(plot.data_labels(first)) == labels(plot)
    for word in ("n", "percent", "n (%)"):
        new = plot.data_labels(word)
        assert not faults(new._layout_of())
        assert (picture(new) == picture(plot)) is (word == first)
    both = " ".join(labels(plot.data_labels("n (%)")))
    assert re.search(r"\d+ \(\d+\.\d\)", both)
    whole = " ".join(labels(plot.data_labels("n (%)", format=".0f")))
    assert re.search(r"\d+ \(\d+\)", whole) and "." not in whole


def test_bars_against_pandas():
    merged = EVENTS.drop_duplicates(["id", "term"]).merge(PEOPLE[["id", "arm"]])
    n = merged.groupby(["term", "arm"]).size()
    size = PEOPLE.groupby("arm").size()
    want = [half_up(n.get((t, a), 0), size[a])
            for a in sorted(size.index) for t in ("Rash", "Cough", "Pain")]  # fmt: skip
    for stats in ("n", "percent"):
        plot = events("bars", "term", stats=stats)().data_labels("n (%)")
        assert sorted(labels(plot)) == sorted(want)


def test_a_label_does_not_change_the_length_of_a_bar():
    plot = EVERY["bars"]()

    def lengths(p: Any) -> list[Any]:
        (panel,) = p._layout_of().plots
        return [[*m.y2] for m in panel.marks if m.part == "bars"]

    assert lengths(plot) == lengths(plot.data_labels("n"))


@pytest.mark.parametrize(
    ("form", "want"),
    [(".0f", "13"), ("xx", "13"), (".2f", "12.50"), (".0%", "13%"), (".3g", "12.5")],
)
def test_the_percent_is_rounded_half_up(form, want):
    assert labels(one_of_eight().data_labels(format=form)) == [want]
    assert labels(one_of_eight().data_labels("n (%)", format=form)) == [f"1 ({want})"]


@pytest.mark.parametrize("form", [".1f", ".0f"])
def test_the_same_text_as_in_the_table(form):
    people = ts.subject_data(PEOPLE.iloc[1:-6], id="id", by="arm")
    table = people.summary(["stage"]).stats(categories="n (%)").precision(percent=form)
    cells = sorted(v for v in table.frame.iloc[1:, 2:].to_numpy().ravel())
    plot = people.plot.bars("stage").data_labels("n (%)", format=form)
    assert sorted(labels(plot)) == cells


def test_very_small_and_very_large_shares():
    people = pd.DataFrame({"id": range(3000), "arm": "All"})
    rows = pd.concat([
        pd.DataFrame({"id": range(2999), "term": "Rash"}),
        pd.DataFrame({"id": [1], "term": "Cough"}),
    ])  # fmt: skip
    plot = ts.plot.bars(rows, "term", id="id", out_of=people).data_labels("n (%)")
    assert labels(plot) == ["2999 (>99.9)", "1 (<0.1)"]


def test_the_last_call_wins_and_one_group_alone():
    plot = EVERY["bars"]().data_labels("n (%)").data_labels("n")
    assert labels(plot) == labels(EVERY["bars"]().data_labels("n"))
    some = labels(EVERY["bars"]().data_labels("n", group="Arm B"))
    assert "10" in some and "50.0" in some


# ---- values


def test_waterfall_values():
    data = pd.DataFrame({"id": range(4), "x": [12.5, 2.5, -0.5, -12.5]})
    plot = ts.plot.waterfall(data, "x", id="id").data_labels()
    assert labels(plot.data_labels(format=".1f"))[1:3] == ["2.5", "−0.5"]
    assert labels(plot.data_labels(format=".0f")) == ["13", "3", "−1", "−13"]
    assert labels(plot.data_labels(format=".2f"))[0] == "12.50"


def test_heatmaps_of_percents_means_and_correlations():
    percents = events("heatmap", "term")()
    assert {"10 (50.0)", "5 (25.0)", "20 (100)", "0"} >= {
        *labels(percents.data_labels("n (%)"))
    }
    means = ts.plot.heatmap(PEOPLE, "y", rows="stage", columns="arm", id="id")
    values = PEOPLE.groupby(["stage", "arm"])["y"].mean()
    want = [str(Decimal(str(round(v, 9))).quantize(Decimal(1), ROUND_HALF_UP))
            for v in values]  # fmt: skip
    assert labels(means.data_labels(format=".0f")) == want
    for plot in (means, EVERY["heatmap"]()):
        with pytest.raises(InputError, match="here a cell is a value"):
            plot.data_labels("n (%)")


def test_longer_labels_make_a_heat_map_wider():
    plot = events("heatmap", "term")()
    wide = plot.data_labels("n (%)", format=".2f")
    assert wide._layout_of().width > plot._layout_of().width
    assert not faults(wide._layout_of())


# ---- what 100% is


@pytest.mark.parametrize("name", ["sankey", "sunburst", "upset", "venn"])
def test_a_note_says_what_all_are(name):
    plot = EVERY[name]()
    assert "Labels =" not in " ".join(plot.notes)
    assert "Labels =" not in " ".join(plot.data_labels("n").notes)
    said = [n for n in plot.data_labels("n (%)").notes if "Labels = n (%) of" in n]
    assert len(said) == 1
    hidden = plot.data_labels("n (%)").data_labels(visible=False)
    assert "Labels =" not in " ".join(hidden.notes)


def test_a_note_for_bars_that_count():
    plot = events("bars", "term", stats="n")().data_labels("percent")
    assert "Labels = percent of the subjects in each group." in plot.notes
    assert "Labels = percent of 8 subjects." in one_of_eight(
        stats="n").data_labels("percent").notes  # fmt: skip
    plain = events("bars", "term")().data_labels("n (%)")
    assert "Labels =" not in " ".join(plain.notes)


def test_the_corners_of_hys_law():
    plot = EVERY["hys_law"]()
    new = plot.data_labels("n (%)", format=".0f")
    assert labels(new)[0] == "High bilirubin only: 4 (7)"
    assert "Labels = n (%) of the subjects with both tests in the plot." in new.notes
    found = new.results.query("group == '' and statistic == 'bilirubin only (%)'")
    assert found["value"].tolist() == [pytest.approx(100 * 4 / 60)]


@pytest.mark.parametrize("name", ["hys_law", "sankey", "sunburst", "upset", "venn"])
def test_stats_is_no_argument_of_a_figure_with_one_kind_of_label(name):
    with pytest.raises(InputError, match=r'data_labels\("n \(%\)"\)'):
        getattr(ts.plot, name)(PEOPLE, stats="n (%)")


@pytest.mark.parametrize("name", COUNTS)
def test_each_percent_is_a_row_of_the_results(name):
    plot = EVERY[name]()
    found = {round(v, 6) for v in plot.results.query("statistic == 'percent'")["value"]
             if v == v}  # fmt: skip
    printed = {float(p) for t in labels(plot.data_labels("percent", format=".6f"))
               for p in re.findall(r"\d+\.\d{6}", t)}  # fmt: skip
    if name == "venn":  # of a whole circle: the sum of its areas
        rows = plot.numbers
        for s in ("Rash", "Cough", "Pain"):
            inside = rows["sets"].str.contains(s)
            found.add(round(100 * rows["subjects"][inside].sum() / rows["of"].max(), 6))
    assert printed and printed <= found


# ---- errors


@pytest.mark.parametrize(
    ("name", "call", "says"),
    [
        ("bars", lambda p: p.data_labels("%"), '"n", "percent" or "n \\(%\\)"'),
        ("bars", lambda p: p.data_labels("mean"), "'mean'"),
        ("bars", lambda p: p.data_labels(format=1), "format= is a precision"),
        ("bars", lambda p: p.data_labels(format="data+1"), "format= is a precision"),
        ("bars", lambda p: p.data_labels("n", format=".0f"), "the labels show n"),
        ("upset", lambda p: p.data_labels(format=".0f"), r'data_labels\("n \(%\)", f'),
        ("waterfall", lambda p: p.data_labels("n (%)"), "here a bar is a value"),
        ("waterfall", lambda p: p.data_labels(format=".0%"), "printed as it is"),
        ("volcano", lambda p: p.data_labels("n"), "no such numbers"),
        ("flow", lambda p: p.data_labels(format=".0f"), "no such numbers"),
        ("bars", lambda p: p.data_labels(digits=0), "format="),
        ("bars", lambda p: p.data_labels(fmt=".0f"), "format="),
    ],
)  # fmt: skip
def test_errors(name, call, says):
    with pytest.raises(InputError, match=says):
        call(EVERY[name]())


@pytest.mark.parametrize("words", [{"stats": "n (%)"}, {"format": ".0f"}])
def test_a_theme_has_no_words_for_the_data(words):
    with pytest.raises(InputError, match="belongs to one figure"):
        ts.plot.Theme().data_labels(**words)


# ---- unusual cases


@pytest.mark.parametrize("name", COUNTS)
@pytest.mark.parametrize("wide", [3.5, 7])
@pytest.mark.parametrize("size", [5, 12])
def test_all_widths_and_letters(name, wide, size):
    plot = EVERY[name]().data_labels("n (%)").layout(width=wide).font(fontsize=size)
    try:
        page = plot._layout_of()
    except InputError as error:  # it says which size would do
        assert "layout(" in str(error) or "fontsize" in str(error)
        return
    assert not faults(page)


def test_stacked_bars_and_panels():
    for more in ({"stack": "grade"}, {"stack": "grade", "stats": "n"}):
        plot = events("bars", "term", **more)().data_labels("n (%)")
        assert not faults(plot._layout_of())
    people = PEOPLE.assign(half=PEOPLE["id"] % 2)
    plot = ts.plot.bars(people, "stage", id="id", by="arm", panels="half")
    new = plot.data_labels("n (%)", format=".0f")
    want = people.groupby(["half", "arm", "stage"]).size()
    size = people.groupby(["half", "arm"]).size()
    assert sorted(t for t in labels(new) if t != "0") == sorted(
        half_up(n, size[h, a], "1") for (h, a, _), n in want.items()
    )


def test_polars_a_study_a_table_and_a_page_of_several():
    study = ts.subject_data(pl.from_pandas(PEOPLE), id="id", by="arm")
    study = study.plot_theme(ts.plot.Theme().data_labels(color="red"))
    plot = study.plot.bars("stage").data_labels("n (%)")
    both = ts.plot.combine([plot, EVERY["upset"]().data_labels("n (%)")])
    assert both._bytes("svg") and plot.show(names=True)
    assert "Labels = n (%)" in " ".join(both.notes)


def test_a_comma_as_decimal_mark():
    plot = one_of_eight().data_labels("n (%)").texts(decimal_mark=",")
    assert labels(plot) == ["1 (12,5)"]


def test_nobody():
    none = EVENTS.iloc[:0]
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    for name in ("bars", "heatmap", "sunburst"):
        what = (["term", "grade"],) if name == "sunburst" else ("term",)
        plot = getattr(ts.plot, name)(none, *what, out_of=people)
        assert "No values" in labels(plot.data_labels("n (%)")), name


def test_a_percent_within_the_rings_lies_in_its_segment():
    page = EVERY["sunburst"]().data_labels("n (%)").layout(width=3.5)._layout_of()
    shapes = [MplPath(np.column_stack([m.x, m.y])) for m in page.marks
              if m.part == "areas"]  # fmt: skip
    (inside,) = [t for t in page.texts if plain(t.line) == "55 (84.6)"]
    assert any(s.contains_points(inside.corners).all() for s in shapes)
