"""``.panel_labels(align=)``: where the label of a panel stands."""

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._measure import width

ARMS = ["Placebo", "Low", "High"]
PEOPLE = pd.DataFrame({
    "id": range(60), "arm": [ARMS[i % 3] for i in range(60)],
    "sex": ["F" if i % 4 else "M" for i in range(60)],
    "age": [40 + 7 * i % 41 for i in range(60)],
})  # fmt: skip


def bars(**words):
    return ts.plot.bars(PEOPLE, "sex", id="id", panels="arm", **words)


def places(figure):
    """For each line of a label: its left end, middle and right end in the panel."""
    page = figure._layout_of()
    plots = {plot.panel.name: plot for plot in page.plots}
    out = []
    for text in page.texts:
        if text.part == "panel_labels":
            plot, wide = plots[text.panel], width(text.line, text.font)
            left = text.x - plot.left
            out.append((left, left + wide / 2 - plot.wide / 2, left + wide - plot.wide))
    assert len(out) == 2 * len(plots)  # the name, and N
    return out


@pytest.mark.parametrize(
    "figure, end",
    [
        (lambda: bars(), 1),
        (lambda: bars().theme("journal"), 0),
        (lambda: bars().theme("journal").panel_labels(align="center"), 1),
        (lambda: bars().panel_labels(align="center").theme("journal"), 1),
        (lambda: bars().panel_labels(align="left"), 0),
        (lambda: bars().panel_labels(align="right"), 2),
        (lambda: bars().panel_labels(align="right").panel_labels(color="red"), 2),
    ],
)
def test_the_label_stands_where_the_user_says(figure, end):
    assert [place[end] for place in places(figure())] == pytest.approx([0] * 6)


@pytest.mark.parametrize("align", ["left", "center", "right"])
def test_a_word_wider_than_its_panel_begins_at_the_panel(align):
    """It cannot be broken. A figure takes it if only a few points are missing."""
    data = PEOPLE.replace({"arm": {"Placebo": "Hydroxychloroquine"}})
    figure = ts.plot.bars(
        data, "sex", one_row_per_subject=True, panels="arm"
    ).panel_labels(align=align)
    page = figure.layout(width=1.6)._layout_of()
    plots = {plot.panel.name: plot for plot in page.plots}
    wide = [
        (text, plots[text.panel]) for text in page.texts
        if text.part == "panel_labels"
        and width(text.line, text.font) > plots[text.panel].wide
    ]  # fmt: skip
    assert wide
    assert [text.x for text, _ in wide] == [plot.left for _, plot in wide]


def test_another_word_stops():
    with pytest.raises(InputError, match="align= is 'left', 'center' or 'right'"):
        bars().panel_labels(align="middle")


def test_the_names_of_the_stages_in_a_flow_chart_do_not_move():
    flow = ts.plot.flow(PEOPLE, by="arm", id="id")
    with pytest.raises(InputError, match="left edge"):
        flow.panel_labels(align="center")


def names(figure):
    return [t.x for t in figure._layout_of().texts if t.part == "panel_labels"]


@pytest.mark.parametrize(
    "figure",
    [
        ts.plot.venn(
            PEOPLE.assign(old=PEOPLE["age"] > 60, woman=PEOPLE["sex"] == "F"),
            ["old", "woman"], id="id", by="arm",
        ),
        ts.plot.butterfly(
            PEOPLE[PEOPLE["arm"] != "High"], "sex", by="arm", id="id"
        ),
    ],
    ids=["venn", "butterfly"],
)  # fmt: skip
def test_figures_with_a_place_of_their_own_keep_it_until_the_user_says_more(figure):
    usual = names(figure)
    assert names(figure.theme("clinical")) == usual
    left, right = (names(figure.panel_labels(align=a)) for a in ("left", "right"))
    assert all(a <= b <= c for a, b, c in zip(left, usual, right, strict=True))
    assert left != right


@pytest.mark.parametrize("align, end", [("left", 0.0), ("center", 0.5), ("right", 1)])
def test_the_lines_of_a_name_wider_than_its_plot_stand_to_each_other_as_said(
    align, end
):
    """The numbers at the right of a forest plot leave room for a name wider than it."""
    long = "A name of a place that is so long that it needs more than one line"
    rows = pd.DataFrame({
        "who": ["A", "B"] * 3,
        "place": ["North"] * 2 + ["South"] * 2 + [long] * 2,
        "hr": 0.8, "low": 0.6, "high": 1.1,
    })  # fmt: skip
    figure = ts.plot.forest(
        rows,
        label="who",
        estimate="hr",
        conf_low="low",
        conf_high="high",
        panels="place",
    ).panel_labels(align=align)
    page = figure._layout_of()
    plot = next(p for p in page.plots if p.panel.name == long)
    lines = [t for t in page.texts if t.part == "panel_labels" and t.panel == long]
    wide = [width(t.line, t.font) for t in lines]
    assert len(lines) > 1 and max(wide) > plot.wide
    places = [t.x + end * w for t, w in zip(lines, wide, strict=True)]
    assert places == pytest.approx([places[0]] * len(lines))
