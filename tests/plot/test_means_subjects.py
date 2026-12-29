"""Means: the single values beside them, and error bars that only go up."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, drawn

import tabular_summary as ts
from tabular_summary import InputError

DOSES = ["50 mg", "100 mg", "200 mg"]
DATA = pd.DataFrame(
    [
        {
            "id": f"{k}{i:02d}", "dose": dose, "arm": "Fed" if i % 2 else "Fasted",
            "auc": (k + 1) * 40 * (1 + 0.09 * ((i * 7) % 11)), "hour": k,
        }
        for k, dose in enumerate(DOSES)
        for i in range(12)
    ]
)  # fmt: skip
SAID: dict[str, Any] = {
    "time": "dose", "id": "id", "levels": {"dose": DOSES}, "line": False,
    "stats": "geometric mean (ci)", "subjects": True,
}  # fmt: skip


def draw(**more: Any) -> Any:
    return ts.plot.means(DATA, "auc", **{**SAID, **more})


def values(plot: Any) -> list[tuple[float, float]]:
    """The symbols of the single values."""
    ax = plot.pages[0].axes[0]
    found = [m for m in ax.lines if m.get_markerfacecolor() == "none"]
    return [(float(x), float(y)) for m in found
            for x, y in zip(*m.get_data(), strict=True)]  # fmt: skip


def test_every_value_is_drawn_and_in_the_numbers() -> None:
    plot = draw()
    assert sorted(y for _, y in values(plot)) == pytest.approx(sorted(DATA["auc"]))
    table = plot.frame
    single = table[table["statistic"] == "value"]
    assert sorted(single["value"]) == pytest.approx(sorted(DATA["auc"]))
    assert set(single["subject"]) == set(DATA["id"])
    means = table[table["statistic"] == "geometric mean"]
    right = [np.exp(np.log(DATA[DATA["dose"] == d]["auc"]).mean()) for d in DOSES]
    assert means["value"].tolist() == pytest.approx(right)
    assert any("Open symbols = individual subjects" in n for n in plot.notes)
    check_readable(plot)


@pytest.mark.parametrize("by", [None, "arm"])
def test_the_mean_stands_beside_the_values(by: str | None) -> None:
    plot = draw(by=by)
    page = plot.pages[0]
    drawn(page)
    ax = page.axes[0]
    pixels = 72 / page.dpi
    table = plot.frame
    for key, rows in table.groupby(["group", "time"]):
        single = rows[rows["statistic"] == "value"]["x"].unique()
        (mean,) = rows[rows["statistic"] != "value"]["x"]
        assert len(single) == 1, key
        a, b = (ax.transData.transform((x, 1))[0] * pixels for x in (single[0], mean))
        assert 7 < b - a < 40, key
    check_readable(plot)


def test_no_symbol_covers_the_one_of_the_next_group() -> None:
    table = draw(by="arm").frame
    here = table[table["time"] == "50 mg"]
    places = sorted({round(x, 4) for x in here["x"]})
    assert len(places) == 4


def test_values_of_0_have_no_place_on_a_log_axis() -> None:
    data = DATA.assign(auc=[0.0, *DATA["auc"][1:]])
    plot = ts.plot.means(data, "auc", **{**SAID, "stats": "median (q1, q3)"},
                         y_axis="log")  # fmt: skip
    assert len(values(plot)) == len(DATA) - 1
    assert any("values of 0 or below" in n for n in plot.notes)


def test_what_the_figure_cannot_do() -> None:
    with pytest.raises(InputError, match="subjects=: with compare="):
        draw(compare="Fed", by="arm")


# ---- bars="up"


def bars(plot: Any, number: int = 0) -> list[tuple[float, float]]:
    ax = plot.pages[0].axes[number]
    found = [m.get_ydata() for m in ax.lines if m.get_gid() == "bar"]
    return [(float(a), float(b)) for a, b in found]


def test_bars_only_up() -> None:
    both, up = (draw(stats="mean (sd)", subjects=False, bars=b) for b in ("both", "up"))
    means = up.frame["value"].tolist()
    assert [a for a, _ in bars(up)] == pytest.approx(means)
    assert [b for _, b in bars(up)] == pytest.approx([b for _, b in bars(both)])
    assert any(n == "Error bars = mean + SD." for n in up.notes)
    check_readable(up)


def test_bars_only_up_on_both_axes_of_a_concentration() -> None:
    plot = ts.plot.concentration(
        DATA, "auc", time="hour", id="id", by="arm", stats="mean (sd)", bars="up"
    )
    for number in (0, 1):
        table = plot.frame
        axis = table[table["axis"] == ["linear", "log"][number]]
        assert sorted(a for a, _ in bars(plot, number)) == pytest.approx(
            sorted(axis["value"])
        )
    check_readable(plot)


def test_up_says_what_the_bar_is() -> None:
    notes = {
        "geometric mean (ci)": "upper limit of the 95% CI",
        "median (q1, q3)": "to third quartile",
        "geometric mean (geometric sd)": "multiplied by the geometric SD",
    }
    for stats, text in notes.items():
        plot = draw(stats=stats, subjects=False, bars="up")
        assert any(text in n and "first quartile" not in n for n in plot.notes), stats
    with pytest.raises(InputError, match="bars"):
        draw(bars="down")
