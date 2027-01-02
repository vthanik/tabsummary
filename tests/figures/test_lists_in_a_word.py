"""One call for several panels and for several lines."""

import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary._errors import InputError

VALUES = pd.DataFrame({
    "test": [t for t in ("ALT", "AST", "ALP") for _ in range(24)],
    "week": [w for _ in range(3) for w in (0, 4, 8, 12) for _ in range(6)],
    "high": [40] * 24 + [35] * 24 + [120] * 24,
    "value": [float(v) for base in (20, 25, 70) for v in range(base, base + 24)],
})  # fmt: skip


def panels(**words):
    return ts.plot.boxplot(VALUES, "value", x="week", panels="test", **words)


def drawn(plot):
    return [p._bytes("svg") for p in plot._pages()]


def test_a_list_of_panels_is_a_call_for_each_of_them():
    plot = panels()
    one = plot.y_axis(limits=(0, 60), panel=["ALT", "AST"])
    two = plot.y_axis(limits=(0, 60), panel="ALT").y_axis(limits=(0, 60), panel="AST")
    assert drawn(one) == drawn(two)
    assert drawn(one) != drawn(plot)


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("boxes", {"color": "gray"}),
        ("add_refline", {"y": 30}),
        ("add_shading", {"y": (20, 30)}),
        ("add_text", {"label": "n.s.", "loc": "upper right"}),
        ("add_points", {"y": "high", "x": "week", "color": "red"}),
    ],
)
def test_every_method_takes_a_list_of_panels(name, words):
    plot = panels()
    one = getattr(plot, name)(**words, panel=["ALT", "AST"])
    two = plot
    for panel in ("ALT", "AST"):
        two = getattr(two, name)(**words, panel=panel)
    assert drawn(one) == drawn(two)


def test_points_in_two_panels_have_one_name_in_the_legend():
    plot = ts.plot.scatter(VALUES, "week", "value", by="high", panels="test")
    high = plot.add_points(x="week", y="value", label="Above", panel=["ALT", "AST"])
    found = texts(high._layout_of(), "legend")
    assert found.count("Above") == 1


def test_a_wrong_panel_in_the_list_is_an_error():
    with pytest.raises(InputError, match="there is no panel 'GGT'"):
        panels().y_axis(limits=(0, 60), panel=["ALT", "GGT"])
    with pytest.raises(InputError, match="panel= is an empty list"):
        panels().y_axis(limits=(0, 60), panel=[])


def test_a_panel_named_twice_gets_one_line():
    plot = panels().add_refline(y=30, panel=["ALT", "ALT"])
    assert len(plot._spec.refs) == 1


def test_a_list_of_values_is_a_line_at_each():
    plot = ts.plot.scatter(VALUES, "week", "value")
    one = plot.add_refline(x=[4, 8], color="red")
    two = plot.add_refline(x=4, color="red").add_refline(x=8, color="red")
    assert drawn(one) == drawn(two)
    assert drawn(plot.add_refline(x=pd.Series([4, 8]), color="red")) == drawn(one)


def test_values_and_panels_together():
    plot = panels().add_refline(y=[30, 40], label="Limit", panel=["ALT", "AST"])
    assert [(r.panel, r.at) for r in plot._spec.refs] == [
        ("ALT", (30,)), ("ALT", (40,)), ("AST", (30,)), ("AST", (40,)),
    ]  # fmt: skip
    assert not faults(plot._layout_of())


def test_an_empty_list_of_values_is_an_error():
    with pytest.raises(InputError, match="x= is an empty list"):
        ts.plot.scatter(VALUES, "week", "value").add_refline(x=[])


def test_a_list_of_labels_is_an_error():
    with pytest.raises(InputError, match="label= is one text"):
        panels().add_refline(y=[30, 40], label=["Low", "High"])
