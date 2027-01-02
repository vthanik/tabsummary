"""``forest(by=)``: several results in one row.

What no test here sees: if the colors and symbols read well. The pictures show it.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

MODELS = pd.DataFrame(
    {
        "part": ["", "Sex", "Sex"] * 2,
        "who": ["All patients", "Women", "Men"] * 2,
        "n": [160, 84, 76] * 2,
        "model": ["Crude"] * 3 + ["Adjusted"] * 3,
        "hr": [0.42, 0.45, 0.41, 0.52, 0.55, 0.61],
        "lo": [0.25, 0.20, 0.20, 0.30, 0.25, 0.31],
        "hi": [0.70, 0.90, 0.84, 0.88, 1.20, 1.18],
        "p": [0.001, 0.026, 0.015, 0.02, 0.14, 0.13],
    }
)
WORDS = {"label": "who", "estimate": "hr", "conf_low": "lo", "conf_high": "hi",
         "measure": "Hazard ratio"}  # fmt: skip


def draw(data: Any = MODELS, **more: Any) -> Any:
    return ts.plot.forest(
        data, **{**WORDS, "by": "model", "row_groups": "part", **more}
    )


def heights(page: Any) -> dict[str, list[float]]:
    """By text beside the plot: how high its middle is."""
    out: dict[str, list[float]] = {}
    for t in page.texts:
        if t.part == "text_columns":
            said = "".join(r.text for r in t.line)
            out.setdefault(said, []).append(t.y + 0.36 * t.font.size)
    return out


def symbols(page: Any, plot: int = 0) -> dict[str, list[float]]:
    """By group: how high its symbols are, from the top."""
    one = page.plots[plot]
    out: dict[str, list[float]] = {}
    for m in one.marks:
        if m.part == "points":
            out.setdefault(m.group, []).append(float(one.at(m.x, m.y)[1][0]))
    return out


def test_each_result_has_a_line_and_the_row_has_one_name() -> None:
    page = draw(columns="n", p_value="p")._layout_of()
    high, at = heights(page), symbols(page)
    assert len(high["Women"]) == len(high["84"]) == 1
    adjusted, crude = at["Adjusted"][1], at["Crude"][1]
    assert adjusted > crude  # from A to Z
    assert high["0.55 (0.25, 1.20)"] == pytest.approx([adjusted], abs=0.5)
    assert high["0.45 (0.20, 0.90)"] == pytest.approx([crude], abs=0.5)
    assert high["0.140"] == pytest.approx([adjusted], abs=0.5)
    middle = (adjusted + crude) / 2
    assert high["Women"] == pytest.approx([middle], abs=0.5)
    assert high["84"] == pytest.approx([middle], abs=0.5)
    assert not faults(page)


def test_the_groups_have_colors_symbols_and_a_legend() -> None:
    plot = draw()
    own = {m.group: (m.own["color"], m.own["marker"])
           for m in plot._spec.panels[0].marks if m.part == "points"}  # fmt: skip
    assert [*own] == ["Adjusted", "Crude"]
    assert len({c for c, _ in own.values()}) == len({s for _, s in own.values()}) == 2
    for m in plot._spec.panels[0].marks:
        if m.part == "error_bars":
            assert m.own["color"] == own[m.group][0]
    page = plot._layout_of()
    assert texts(page, "legend") == ["Adjusted", "Crude"]
    assert len(texts(plot.legend("right", title="Model")._layout_of(), "legend")) == 3
    red = plot.group("Crude", color="#c8553d")._looks()
    assert red.look("points", "Crude", own={"color": "blue"})["color"] == "#c8553d"


def test_levels_set_the_order_and_the_names() -> None:
    first = draw(levels={"model": ["Crude", "Adjusted"]})
    at = symbols(first._layout_of())
    assert at["Crude"][0] > at["Adjusted"][0]
    more = draw(levels={"model": ["Crude", "Mixed", "Adjusted"]})
    assert "No result: Mixed." in more.notes
    assert texts(more._layout_of(), "legend") == ["Crude", "Adjusted"]
    named = draw(levels={"model": {"Not adjusted": "Crude", "Adjusted": "Adjusted"}})
    assert texts(named._layout_of(), "legend") == ["Not adjusted", "Adjusted"]


@pytest.mark.parametrize("many", [1, 3, 9])
def test_any_number_of_groups_has_room(many: int) -> None:
    rows = [(who, f"Model {k}", 0.5 + k / 20) for k in range(many)
            for who in ("Women", "Men", "All")]  # fmt: skip
    data = pd.DataFrame(rows, columns=["who", "model", "hr"])
    data = data.assign(lo=data["hr"] - 0.2, hi=data["hr"] + 0.3)
    plot = draw(data, row_groups=None)
    for wide, size in ((3.5, 5), (7, 12)):
        page = plot.layout(width=wide).font(fontsize=size)._layout_of()
        assert not faults(page)
    at = symbols(page)
    if many > 1:
        apart = -np.diff([at[f"Model {k}"][0] for k in range(many)])
        assert apart.min() >= 12  # the letters of two lines do not touch
        rows_ = at["Model 0"]
        assert rows_[0] - rows_[1] > many * apart.min()  # rows are farther apart


def test_the_stripe_is_behind_the_whole_row() -> None:
    page = draw(row_groups=None)._layout_of()
    at = symbols(page)
    (stripe,) = [b for b in page.boxes if b.part == "stripes"]
    for group in ("Crude", "Adjusted"):
        assert stripe.y < at[group][1] < stripe.y + stripe.h
        assert not stripe.y < at[group][0] < stripe.y + stripe.h


def test_different_numbers_in_a_column_stand_at_their_results() -> None:
    page = draw(MODELS.assign(n=[160, 84, 76, 150, 84, 70]), columns="n")._layout_of()
    high, at = heights(page), symbols(page)
    assert high["160"] == pytest.approx([at["Crude"][0]], abs=0.5)
    assert high["150"] == pytest.approx([at["Adjusted"][0]], abs=0.5)
    assert len(high["84"]) == 1


def test_a_missing_result_leaves_its_line_empty_and_a_note_names_it() -> None:
    plot = draw(MODELS.drop(index=5), columns="n")
    page = plot._layout_of()
    assert "No result: Men, Adjusted." in plot.notes
    at, high = symbols(page), heights(page)
    assert len(at["Adjusted"]) == 2
    assert high["0.41 (0.20, 0.84)"][0] < high["Men"][0]  # its line stays the second
    assert len(high["76"]) == 1
    apart = np.diff(high["0.41 (0.20, 0.84)"] + at["Crude"][-2:-1])  # Women, Men
    full = symbols(draw(columns="n")._layout_of())["Crude"]
    assert apart == pytest.approx([full[-2] - full[-1]], abs=0.5)  # keeps its room
    few = draw(MODELS.iloc[[0, 1, 2, 3]], row_groups=None)
    assert "No result: Women, Adjusted; Men, Adjusted." in few.notes


def test_many_missing_results_are_counted() -> None:
    rows = [(f"Site {i}", "Crude", 0.5, 0.4, 0.6) for i in range(9)]
    rows.append(("Site 0", "Adjusted", 0.5, 0.4, 0.6))
    data = pd.DataFrame(rows, columns=["who", "model", "hr", "lo", "hi"])
    (note,) = [n for n in draw(data, row_groups=None).notes if "No result" in n]
    assert note.endswith("Site 4, Adjusted; and 4 more.")


def test_an_empty_estimate_is_not_estimable() -> None:
    data = MODELS.copy()
    data.loc[5, ["hr", "lo", "hi"]] = None
    plot = draw(data)
    page = plot._layout_of()
    assert len(heights(page)["NE"]) == 1
    assert len(symbols(page)["Adjusted"]) == 2
    assert not any("No result" in n for n in plot.notes)
    assert any("NE, not estimable" in n for n in plot.notes)


def test_a_group_that_is_missing_in_a_panel() -> None:
    crude = MODELS[MODELS["model"] == "Crude"]
    two = pd.concat([MODELS.assign(end="Death"), crude.assign(end="Relapse")])
    plot = draw(two, panels="end", row_groups=None)
    page = plot._layout_of()
    assert [*symbols(page, 1)] == ["Crude"]
    (note,) = [n for n in plot.notes if "No result" in n]
    assert "All patients, Adjusted (Relapse)" in note
    assert "Death" not in note
    assert not faults(page)


def test_the_axis_cuts_an_interval_with_an_arrow() -> None:
    page = draw().x_axis(limits=(0.25, 1))._layout_of()
    heads = {m.group for m in page.marks if m.part == "error_bars"}
    assert heads == {"Crude", "Adjusted"}


def test_the_overall_row_is_bold_and_keeps_the_symbols_of_the_groups() -> None:
    plot = draw(overall="All patients")
    marks = [m for m in plot._spec.panels[0].marks if m.part == "points"]
    assert len({(m.group, m.own["marker"]) for m in marks}) == 2
    bold = {"".join(r.text for r in t.line)
            for t in plot._layout_of().texts if t.font.bold}  # fmt: skip
    assert "All patients" in bold


def test_a_weight_changes_the_size_of_the_symbols() -> None:
    plot = draw(weight="n")
    sizes = {m.own["markersize"] for m in plot._spec.panels[0].marks
             if m.part == "points"}  # fmt: skip
    assert len(sizes) == 3
    assert any(n.startswith("The size of the symbols increases") for n in plot.notes)


def test_a_hidden_group_takes_its_texts_along() -> None:
    page = draw().group("Crude", visible=False)._layout_of()
    assert "0.55 (0.25, 1.20)" in texts(page)
    assert "0.45 (0.20, 0.90)" not in texts(page)
    assert "Women" in texts(page)


def test_the_numbers_say_which_result_they_are() -> None:
    plot = draw(p_value="p")
    numbers, results = plot.numbers, plot.results
    assert {*numbers["group"]} == {*results["group"]} == {"Crude", "Adjusted"}
    one = results[(results["label"] == "Men") & (results["group"] == "Crude")]
    assert dict(zip(one["statistic"], one["value"], strict=True)) == {
        "hazard ratio": 0.41, "hazard ratio ci low": 0.20,
        "hazard ratio ci high": 0.84, "p-value": 0.015,
    }  # fmt: skip
    assert "group" not in ts.plot.forest(MODELS[:3], **WORDS).numbers


def test_polars_gives_the_same_figure() -> None:
    a, b = draw()._layout_of(), draw(pl.from_pandas(MODELS))._layout_of()
    assert texts(a) == texts(b)


def test_a_row_keeps_its_name_for_texts_and_shades() -> None:
    page = draw().add_text("few", x=0.3, y="Men")._layout_of()
    few = next(t for t in page.texts if t.line[0].text == "few")
    assert few.y + 0.36 * few.font.size == pytest.approx(heights(page)["Men"][0])


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"data": pd.concat([MODELS, MODELS[:1]])},
         "two rows 'All patients' for 'Crude'.*row_groups= or panels="),
        ({"by": None}, "two rows 'All patients'.*row_groups=, by= or panels="),
        ({"by": "modl"}, "by=.*modl"),
        ({"data": MODELS.assign(model=["Crude"] * 5 + [None])}, "by=: .*'Men'"),
        ({"by": "who"}, "by= and label= .*same variable"),
        ({"levels": {"model": ["Crude"]}}, "levels=: model also holds 'Adjusted'"),
        ({"levels": {"who": ["Men"]}}, "levels=: .*'who'"),
        ({"levels": ["Crude", "Adjusted"]}, r"levels=\{'model': \['Crude', 'Adj"),
        ({"levels": {"model": {"A": "Crude", "B": ["Crude", "Adjusted"]}}},
         "is in 'A' and in 'B'"),
        ({"by": None, "levels": {"who": ["Men"]}, "data": MODELS[:3]}, "levels=.*by="),
        ({"group": "model"}, "Write by="),
        ({"hue": "model"}, "Write by="),
    ],
)  # fmt: skip
def test_what_a_figure_with_several_results_does_not_take(words, says) -> None:
    with pytest.raises(InputError, match=says):
        draw(**words)


def test_a_table_has_its_rows_already() -> None:
    people = pd.DataFrame(
        {"id": range(80), "arm": ["A", "B"] * 40, "sex": ["F", "F", "M", "M"] * 20,
         "days": range(1, 81)}
    )  # fmt: skip
    table = ts.table(people, id="id", columns="arm", subgroups="sex")
    table = table.add_summary("days").add_comparison("difference (ci)", reference="A")
    for words in ({"by": "sex"}, {"levels": {"sex": ["F", "M"]}}):
        with pytest.raises(InputError, match="one data frame"):
            ts.plot.forest(table, **words)


def test_without_by_there_is_no_legend_to_change() -> None:
    plot = ts.plot.forest(MODELS[:3], **WORDS)
    with pytest.raises(InputError, match="by="):
        plot.legend("top")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert texts(plot._layout_of(), "legend") == []
