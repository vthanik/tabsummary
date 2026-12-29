"""Box plots: numbers below each box, values beyond the axis, marked values."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

ONE = pd.DataFrame(
    {
        "id": range(90),
        "arm": list("ABC") * 30,
        "v": np.random.default_rng(1).normal(50, 9, 90),
    }
)
DATA = pd.concat([ONE.assign(week=w, v=ONE["v"] + w) for w in range(0, 30, 5)])
SAID: dict[str, Any] = {"id": "id", "by": "arm", "time": "week"}


def _texts(plot: ts.plot.Figure, name: str) -> list[tuple[float, str]]:
    """The numbers in the row with this name, from left to right."""
    plot.pages[0].canvas.draw()
    texts = [t for t in plot.axes.texts if t.get_visible()]
    (head,) = [t for t in texts if t.get_text() == name]
    row = [t for t in texts if t.xyann[1] == head.xyann[1] and t is not head]
    row = [t for t in row if t.xy[1] == head.xy[1]]
    return sorted((float(t.xy[0]), t.get_text()) for t in row)


def test_beside_puts_each_number_below_its_box() -> None:
    plot = ts.plot.boxplot(
        DATA, "v", **SAID, numbers_below=["n", "median", "max"], beside=True
    )
    check_readable(plot)
    rows = _texts(plot, "Median")
    boxes = sorted(p.get_path().vertices[:, 0].mean() for p in plot.axes.patches)
    assert len(rows) == len(boxes) == 18
    for (x, text), (_, own) in zip(
        rows, DATA.groupby(["week", "arm"])["v"], strict=True
    ):
        assert text == f"{own.median():.1f}"
        assert min(abs(np.array(boxes) - x)) < 1
    assert words(plot.pages[0]).count("Median") == 1
    with pytest.raises(InputError, match=r"beside=True.*size=\("):
        ts.plot.boxplot(DATA, "v", **SAID, beside=True, size=(3.2, 4))


def test_values_beyond_the_axis_are_counted() -> None:
    plot = ts.plot.boxplot(DATA, "v", **SAID, y_axis={"max": 70})
    check_readable(plot)
    want = [int((g["v"] > 70).sum()) for _, g in DATA.groupby(["week", "arm"])]
    assert [int(t) for _, t in _texts(plot, "n > 70")] == want
    assert plot.numbers["above"].sum() == sum(want) > 0
    assert "Numbers above the plot = values above 70" in " ".join(plot.notes)
    whole = ts.plot.boxplot(DATA, "v", **SAID, y_axis={"max": 200})
    assert "above" not in whole.numbers


def test_values_beyond_the_axis_in_rows_of_the_groups() -> None:
    many = pd.concat([DATA] * 5).assign(id=lambda d: range(len(d)))
    plot = ts.plot.boxplot(many, "v", **SAID, y_axis={"max": 30}, size=(3.4, 4))
    here = many[many["arm"] == "B"].groupby("week")["v"]
    want = [int((v > 30).sum()) for _, v in here]
    assert [int(t) for _, t in _texts(plot, "n > 30, B")] == want


@pytest.mark.parametrize("points", ["outliers", "all", False])
def test_marked_values_stand_at_their_height(points: Any) -> None:
    marks = {"High": {"where": {"v": ">75"}, "color": "red", "symbol": "diamond"}}
    plot = ts.plot.boxplot(DATA, "v", **SAID, points=points, marks=marks)
    check_readable(plot)
    red = [v for v in plot.axes.lines if v.get_markerfacecolor() == "#FF0000"
           or v.get_markerfacecolor() == "red"]  # fmt: skip
    high = DATA[DATA["v"] > 75]
    np.testing.assert_allclose(
        sorted(float(v.get_ydata()[0]) for v in red), sorted(high["v"])
    )
    assert f"High ({high['id'].nunique()})" in words(plot.pages[0])


def test_symbols_of_the_values() -> None:
    plot = ts.plot.boxplot(DATA, "v", **SAID, symbols={"A": "open square"})
    signs = {v.get_marker() for v in plot.axes.lines if v.get_ls() == "None"}
    assert signs == {"D", "o", "s"} or signs == {"D", "s"}
    assert "Symbols = values beyond the whiskers." in plot.notes


def test_errors() -> None:
    with pytest.raises(InputError, match="marks=: write a name"):
        ts.plot.boxplot(DATA, "v", **SAID, marks={"High": {"color": "red"}})
    with pytest.raises(InputError, match="'day' is not known here"):
        said = {"High": {"where": {"v": ">75"}, "day": "week"}}
        ts.plot.boxplot(DATA, "v", **SAID, marks=said)
