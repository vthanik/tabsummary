"""A visit that stands apart keeps its own values, wherever it is in the data."""

from __future__ import annotations

import pandas as pd
import pytest

import tabular_summary as ts
from tabular_summary import InputError

MEDIANS = {"Baseline": 12.5, "Week 8": 22.0, "Week 24": 31.5, "Last": 31.0}
COUNTS = {"Baseline": 6, "Week 8": 5, "Week 24": 4, "Last": 5}


def visits() -> pd.DataFrame:
    """``Last`` comes second in the order of the data, after ``Baseline``."""
    rows = [
        (i, visit, week, 10 * number + i)
        for number, (visit, week, size) in enumerate(
            [("Baseline", 0, 6), ("Week 8", 8, 5), ("Week 24", 24, 4)], 1
        )
        for i in range(size)
    ]
    data = pd.DataFrame(rows, columns=["id", "visit", "week", "y"])
    last = data[data["week"] > 0].drop_duplicates("id", keep="last")
    return pd.concat([data, last.assign(visit="Last", week=4)], ignore_index=True)


@pytest.mark.parametrize("figure", ["boxplot", "means", "lines"])
@pytest.mark.parametrize("time", ["visit", "week"])
def test_a_visit_apart_keeps_its_values(figure: str, time: str) -> None:
    said = {"visit": "Last", "week": {"Last": 4}}[time]
    names = {"0": "Baseline", "8": "Week 8", "24": "Week 24"}
    more = {"stats": "median (q1, q3)"} if figure == "means" else {}
    plot = getattr(ts.plot, figure)(
        visits(), "y", time=time, id="id", apart=said, **more
    )
    found = plot.numbers.assign(time=lambda t: t["time"].map(str).replace(names))
    if figure == "lines":
        got = found.groupby("time")["value"].agg(["median", "size"])
        assert got["median"].to_dict() == MEDIANS
        assert got["size"].to_dict() == COUNTS
        return
    middle = "median" if figure == "boxplot" else "value"
    assert dict(zip(found["time"], found[middle], strict=True)) == MEDIANS
    assert dict(zip(found["time"], found["n"], strict=True)) == COUNTS


def test_no_hole_where_the_visit_was() -> None:
    plot = ts.plot.boxplot(visits(), "y", time="visit", id="id", apart="Last")
    places = plot.pages[0].axes[0].get_xticks()
    assert list(places[:3]) == [0, 8, 24]
    assert places[3] > 24


def test_a_new_name_must_not_be_there_already() -> None:
    with pytest.raises(InputError, match="there is already a visit 'Week 8'"):
        ts.plot.means(visits(), "y", time="visit", id="id", apart={"Week 8": "Last"})
