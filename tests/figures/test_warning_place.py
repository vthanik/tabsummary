"""A warning names the line of the user's program, never a line of the package."""

import warnings
from types import SimpleNamespace as Look

import pandas as pd
import pytest

import tabsummary as ts

DATA = pd.DataFrame({"y": [1.0, 2, 3, 4, 5, 6, 7, 8], "g": ["A", "B"] * 4})


def _covered():
    """A figure whose box covers data, so that the layout warns."""
    plot = ts.plot.boxplot(DATA, "y", by="g", horizontal=True).add_comparison(
        "p-value", reference="A"
    )
    plot = plot.groups(colors=["gray", "black"]).axis_table("n", "p-value")
    return plot.add_text("Example", loc="lower right", border=True)


def _places(call):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        call()
    return [(one.filename, str(one.message)) for one in seen]


@pytest.mark.parametrize(
    "call",
    [
        lambda p, to: p.notes,
        lambda p, to: repr(p),
        lambda p, to: p._repr_html_(),
        lambda p, to: p.save(to / "a.png"),
        lambda p, to: p.save(to / "a.html"),
        lambda p, to: p._repr_png_(),
        lambda p, to: p.show(names=True),
        lambda p, to: ts.plot.combine([[p, p]]).save(to / "b.png"),
        lambda p, to: ts.plot.combine([[p, p]]).notes,
    ],
)
def test_a_warning_of_the_layout_names_the_line_of_the_program(call, tmp_path):
    seen = _places(lambda: call(_covered(), tmp_path))
    assert {name for name, _ in seen} == {__file__}


def test_a_report_names_the_line_of_the_program(tmp_path):
    tr = pytest.importorskip("tabreport")
    seen = _places(lambda: tr.Report(_covered()).save(tmp_path / "a.pdf"))
    assert {name for name, _ in seen} == {__file__}


def test_a_look_that_does_not_fit_names_the_line_of_the_program():
    short = Look(colors=["gray"])
    for call in (
        lambda: _covered().theme(short),
        lambda: _covered().title("\U00013000")._repr_png_(),
        lambda: ts.plot.combine([[_covered().layout(width="89mm")]]),
    ):
        seen = _places(call)
        assert {name for name, _ in seen} == {__file__}
