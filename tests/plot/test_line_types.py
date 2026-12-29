"""``line_types=`` and ``symbols=`` reach every figure that says it knows them."""

from __future__ import annotations

import inspect

import numpy as np
import pandas as pd
import pytest
from reading import check_readable

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot._base import SOME

rng = np.random.default_rng(5)
N = 24
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": ["A", "B"] * (N // 2),
        "x": rng.normal(50, 9, N).round(1),
        "y": rng.normal(80, 9, N).round(1),
        "dose": [0, 0, 10, 10, 20, 20] * (N // 6),
        "ill": ([1, 0, 0, 1, 1] * N)[:N],
        "end": ([1, 2, 0] * N)[:N],
        "days": rng.integers(5, 90, N),
    }
)
VISITS = pd.concat(
    [PEOPLE.assign(week=w, v=PEOPLE["x"] + w * 2) for w in (0, 1, 2)], ignore_index=True
)
LABS = pd.concat(
    [
        PEOPLE.assign(test="ALT", v=PEOPLE["x"]),
        PEOPLE.assign(test="BILI", v=PEOPLE["y"]),
    ]
)
EVENTS = PEOPLE[["id"]].iloc[:15].assign(term=["Rash", "Ache", "Ache"] * 5)
BY = {"id": "id", "by": "arm"}
OF = {**BY, "out_of": PEOPLE[["id", "arm"]]}
DRAW = {
    "survival": lambda **w: ts.plot.survival(
        PEOPLE, time="days", event={"ill": 1}, **BY, **w
    ),
    "cumulative_incidence": lambda **w: ts.plot.cumulative_incidence(
        PEOPLE, time="days", event={"end": 1}, competing={"end": 2}, **BY, **w
    ),
    "hazard": lambda **w: ts.plot.hazard(
        PEOPLE, time="days", event={"ill": 1}, **BY, **w
    ),
    "radar": lambda **w: ts.plot.radar(
        EVENTS.assign(term=["Rash", "Ache", "Pain"] * 5), "term", **OF, **w
    ),
    "boxplot": lambda **w: ts.plot.boxplot(
        VISITS, "v", time="week", points="all", **BY, **w
    ),
    "means": lambda **w: ts.plot.means(VISITS, "v", time="week", **BY, **w),
    "lines": lambda **w: ts.plot.lines(VISITS, "v", time="week", **BY, **w),
    "concentration": lambda **w: ts.plot.concentration(
        VISITS, "v", time="week", **BY, **w
    ),
    "ecdf": lambda **w: ts.plot.ecdf(PEOPLE, "x", **BY, **w),
    "roc": lambda **w: ts.plot.roc(PEOPLE, "x", event={"ill": 1}, **BY, **w),
    "qq": lambda **w: ts.plot.qq(PEOPLE, "x", **BY, **w),
    "pairs": lambda **w: ts.plot.pairs(
        PEOPLE.assign(z=PEOPLE["x"] + PEOPLE["y"]), ["x", "y", "z"], by="arm", **w
    ),
    "scatter": lambda **w: ts.plot.scatter(PEOPLE, "x", "y", line=True, **BY, **w),
    "dose_response": lambda **w: ts.plot.dose_response(
        PEOPLE, "y", dose="dose", **BY, **w
    ),
    "bland_altman": lambda **w: ts.plot.bland_altman(PEOPLE, "x", "y", **BY, **w),
    "shift": lambda **w: ts.plot.shift(PEOPLE, "y", start="x", **BY, **w),
    "hys_law": lambda **w: ts.plot.hys_law(
        LABS, "v", test="test", liver="ALT", bilirubin="BILI", upper=20, **BY, **w
    ),
    "dots": lambda **w: ts.plot.dots(EVENTS, "term", compare="A", **OF, **w),
    "volcano": lambda **w: ts.plot.volcano(EVENTS, "term", compare="A", **OF, **w),
    "spider": lambda **w: ts.plot.spider(VISITS, "v", time="week", **BY, **w),
}


def knows(name: str, word: str) -> bool:
    return word in inspect.signature(getattr(ts.plot, name)).parameters


def drawn(plot, what: str) -> set:
    """The markers or line types of everything on the first page, and in its legend."""
    page = plot.pages[0]
    lines = [x for ax in page.axes for x in ax.lines]
    if what == "symbols":
        return {str(x.get_marker()) for x in lines}
    return {str(x._dash_pattern) for x in lines if x.get_linestyle() != "None"}


def test_no_figure_is_forgotten():
    named = {
        n for n in ts.plot.__all__ if n != "Figure" if any(knows(n, w) for w in SOME)
    }
    assert named == set(DRAW)


@pytest.mark.parametrize("name", DRAW)
def test_symbols(name):
    if not knows(name, "symbols"):
        with pytest.raises(InputError, match=r"symbols= has no meaning"):
            DRAW[name](symbols="star")
        return
    plot = DRAW[name](symbols={"B": "star"})
    assert "*" in drawn(plot, "symbols")
    assert "*" not in drawn(DRAW[name](), "symbols")
    keys = [e.look.get("marker") for s in plot.pages[0].sections for e in s.entries]
    # One group against another needs no legend, and a box shows the group itself.
    assert "*" in keys or not keys or name == "boxplot"
    check_readable(plot)


@pytest.mark.parametrize("name", DRAW)
def test_line_types(name):
    if not knows(name, "line_types"):
        with pytest.raises(InputError, match=r"line_types= has no meaning"):
            DRAW[name](line_types="dotted")
        return
    plain, plot = DRAW[name](), DRAW[name](line_types={"B": ":"})
    assert drawn(plot, "line_types") - drawn(plain, "line_types")
    keys = [e.look.get("linestyle") for s in plot.pages[0].sections for e in s.entries]
    assert ":" in keys


def test_thin_lines_take_the_type_and_symbol_only_when_asked():
    many = pd.concat([VISITS.assign(id=VISITS["id"] + 100 * i) for i in range(3)])
    words = {"time": "week", **BY}
    plain = ts.plot.lines(many, "v", **words)
    assert drawn(plain, "symbols") == {"None"}
    asked = ts.plot.lines(many, "v", **words, symbols={"B": "star"}, line_types=":")
    assert "*" in drawn(asked, "symbols")
    assert {x.get_linestyle() for x in asked.axes.lines} == {":"}


def test_words_that_need_a_line():
    with pytest.raises(InputError, match=r"there is no line. Add line=True"):
        ts.plot.scatter(PEOPLE, "x", "y", line_types="solid", **BY)
    with pytest.raises(InputError, match=r"with line=False there are no lines"):
        ts.plot.means(VISITS, "v", time="week", line=False, line_types="solid", **BY)


@pytest.mark.parametrize("name", [n for n in DRAW if knows(n, "symbols")])
def test_open_symbols(name):
    plot = DRAW[name](symbols={"B": "open circle"})
    looks = [e.look for s in plot.pages[0].sections for e in s.entries]
    lines = [x for ax in plot.pages[0].axes for x in ax.lines]
    faces = {x.get_markerfacecolor() for x in lines if x.get_marker() == "o"}
    assert faces & {"white", "none"}
    assert not any("open" in str(x.get_marker()) for x in lines)
    known = [e.get("marker") for e in looks]
    assert not looks or "open o" in known or name == "boxplot"
    check_readable(plot)


@pytest.mark.parametrize("name", ["dots", "scatter", "dose_response"])
def test_a_circle_is_full_unless_it_is_open(name):
    both = {"A": "circle", "B": "square"}
    lines = [x for ax in DRAW[name](symbols=both).pages[0].axes for x in ax.lines]
    for sign in "os":
        faces = {x.get_markerfacecolor() for x in lines if x.get_marker() == sign}
        assert faces and not faces & {"white", "none"}


def test_an_unknown_open_symbol():
    with pytest.raises(InputError, match="'open line' is not a symbol"):
        DRAW["means"](symbols="open line")
