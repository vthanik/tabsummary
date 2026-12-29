"""``panel_columns=``: how many panels stand in a row, in every figure with panels."""

from __future__ import annotations

import inspect

import pytest
from reading import check_readable, drawn
from test_rules import BY_GROUP, OTHERS, PEOPLE, TABLES, draw

import tabular_summary as ts
from tabular_summary import InputError

WITH = [
    name
    for name in [*BY_GROUP, "states"]
    if "panel_columns" in inspect.signature(getattr(ts.plot, name)).parameters
]


def _panels(name: str, **words: int) -> ts.plot.Figure:
    if name == "states":
        return OTHERS[name](by="arm", **words)
    if name == "concentration":
        words["scale"] = "linear"  # type: ignore[assignment]
    if name in TABLES:
        stages = PEOPLE[["id", "stage"]]
        words["data"] = TABLES[name].merge(stages)  # type: ignore[assignment]
    return draw(name, panels="stage", **words)


def test_every_figure_with_panels_knows_the_word() -> None:
    alone = {"heatmap", "forest", "profile"}  # beside or above each other, one axis
    for name in ts.plot.__all__:
        known = inspect.signature(getattr(ts.plot, name)).parameters
        if "panels" in known and name not in alone:
            assert "panel_columns" in known, name
    assert len(WITH) > 20


@pytest.mark.filterwarnings("ignore:roc")
@pytest.mark.parametrize("name", WITH)
@pytest.mark.parametrize("columns", [1, 2])
def test_so_many_panels_stand_in_a_row(name: str, columns: int) -> None:
    plot = _panels(name, panel_columns=columns)
    for page in plot.pages:
        drawn(page)
        plots = [a.get_position() for a in page.axes]
        lefts = {round(p.x0, 2) for p in plots}
        assert len(lefts) == columns or (name == "histogram" and columns == 2)
        assert len({round(p.y1, 2) for p in plots}) == -(-len(plots) // columns)
    check_readable(plot)


@pytest.mark.parametrize("wrong", [0, 1.5, True, "2"])
def test_a_wrong_number(wrong: object) -> None:
    with pytest.raises(InputError, match="panel_columns=: write a whole number"):
        _panels("means", panel_columns=wrong)  # type: ignore[arg-type]
