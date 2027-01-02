"""``per_page=``: so many plots in one picture, and the others in the next ones."""

from inspect import signature

import pandas as pd
import pytest
from looking import faults, texts
from test_every_figure import FIGURES, LIVER, PEOPLE, VISITS

import tabsummary as ts
from tabsummary._errors import InputError

OF_ROWS = {"bars", "butterfly", "dots", "forest", "heatmap", "swimmer"}
WITH_PANELS = [
    name for name in FIGURES
    if "panels" in signature(getattr(ts.plot, name)).parameters and name not in OF_ROWS
]  # fmt: skip
SEVERAL = {"id": "id", "by": "arm", "panels": "stage"}


@pytest.mark.filterwarnings("ignore:roc")
@pytest.mark.parametrize("name", WITH_PANELS)
def test_the_plots_are_those_of_the_whole_figure(name):
    words = {"panels": "stage"}
    if name == "hys_law":
        words["data"] = LIVER.merge(PEOPLE[["id", "stage"]])
    whole = FIGURES[name](**words)
    plot = FIGURES[name](per_page=2, **words)
    pages = plot._pages()
    names = [p.name for p in whole._spec.panels]
    assert [[p.name for p in one._spec.panels] for one in pages] == [
        names[i : i + 2] for i in range(0, len(names), 2)
    ]
    assert plot.numbers.equals(whole.numbers)
    assert plot.results.equals(whole.results)
    scales = {p.panel.name: p for p in whole._layout_of().plots}
    for one in pages:
        page = one._layout_of()
        bad = [f for f in faults(page) if "lies in a plot" not in f or name != "radar"]
        assert bad == []
        for p in page.plots:
            same = scales[p.panel.name]
            assert (p.x.scale.low, p.x.scale.high) == pytest.approx(
                (same.x.scale.low, same.x.scale.high)
            )
            assert (p.y.scale.low, p.y.scale.high) == pytest.approx(
                (same.y.scale.low, same.y.scale.high)
            )


def test_all_plots_are_equally_large():
    pages = ts.plot.boxplot(PEOPLE, "y", per_page=2, **SEVERAL)._pages()
    wide = [p.wide for one in pages for p in one._layout_of().plots]
    assert len(wide) == 3 and wide[1:] == pytest.approx(wide[:1] * 2, rel=0.02)
    five = PEOPLE.assign(stage=PEOPLE["id"] % 5)
    last = ts.plot.boxplot(five, "y", per_page=4, **SEVERAL)._pages()[1]
    assert last._layout_of().plots[0].wide == pytest.approx(wide[0], rel=0.02)


def test_each_page_says_which_it_is(tmp_path):
    plot = ts.plot.boxplot(PEOPLE, "y", per_page=2, **SEVERAL)
    assert [a[-16:] for a in plot.alt.split("\n")] == [
        ", picture 1 of 2", ", picture 2 of 2",
    ]  # fmt: skip
    plot.title("Values {page}").save(tmp_path / "a-{page}.png", tmp_path / "a.pdf")
    assert {p.name for p in tmp_path.iterdir()} == {"a-1.png", "a-2.png", "a.pdf"}
    with pytest.raises(InputError, match=r'save\("a-\{page\}.png"\)'):
        plot.save(tmp_path / "a.png")


def test_each_plot_has_its_own_axis_if_the_units_differ():
    tests = {"id": "id", "by": "arm", "panels": "test"}
    data = LIVER.assign(value=LIVER["value"].where(LIVER["test"] == "ALT", 0.1))
    one, two = ts.plot.boxplot(data, "value", per_page=1, **tests)._pages()
    (a,), (b,) = one._layout_of().plots, two._layout_of().plots
    assert a.y.scale.high > 20 > 1 > b.y.scale.high


def test_steps_reach_the_plots_of_every_page():
    plot = ts.plot.boxplot(PEOPLE, "y", per_page=2, **SEVERAL)
    last = plot._spec.panels[-1].name
    lined = plot.add_refline(y=30, panel=last).add_points(
        where={"y": ">40"}, color="red"
    )
    one, two = lined._pages()
    assert [r.panel for r in two._spec.refs] == [last]
    assert sum(len(m.x) for s in (one, two) for p in s._spec.panels
               for m in p.marks if m.key) == (PEOPLE["y"] > 40).sum()  # fmt: skip
    tested = plot.add_comparison("p-value", reference="Arm A").add_bracket()
    marks = [sum(t.startswith("p =") for t in texts(p._layout_of()))
             for p in tested._pages()]  # fmt: skip
    assert marks == [4, 2]
    said = plot.add_text("here", loc="upper left", panel=last)
    assert ["here" in texts(p._layout_of()) for p in said._pages()] == [False, True]
    with pytest.raises(InputError, match="there is no panel 'V'"):
        plot.add_refline(y=30, panel="V")


def test_several_columns_and_pages_in_parts():
    plot = ts.plot.histogram(PEOPLE, ["x", "y", "days"], id="id", per_page=2)
    assert [len(p._spec.panels) for p in plot._pages()] == [2, 1]
    plot = ts.plot.means(
        VISITS, "y", x="week", id="id", panels="stage", pages="arm", per_page=2
    )
    assert [dict(p._spec.file) for p in plot._pages()][:3] == [
        {"arm": "Arm A", "page": "1"},
        {"arm": "Arm A", "page": "2"},
        {"arm": "Arm B", "page": "1"},
    ]


def test_enough_room_is_one_picture():
    one = ts.plot.qq(PEOPLE, "x", per_page=9, **SEVERAL)
    assert one._bytes("svg") == ts.plot.qq(PEOPLE, "x", **SEVERAL)._bytes("svg")


@pytest.mark.parametrize("wrong", [0, -1, 2.5, "6", True])
def test_what_is_no_number_of_plots(wrong):
    with pytest.raises(InputError, match="per_page=: write a number of plots, 6, not"):
        ts.plot.boxplot(PEOPLE, "y", per_page=wrong, **SEVERAL)


def test_one_plot_has_no_pages():
    with pytest.raises(InputError, match="per_page=: this figure has one plot"):
        ts.plot.boxplot(PEOPLE, "y", id="id", per_page=6)


def test_a_figure_of_several_pictures_is_not_combined():
    plot = ts.plot.boxplot(PEOPLE, "y", per_page=2, **SEVERAL)
    with pytest.raises(InputError, match="has 2 pictures"):
        ts.plot.combine([[plot, plot]])


def test_a_picture_with_one_plot_does_not_speak_of_panels():
    rows = pd.DataFrame(
        {"id": range(30), "test": ["A", "B", "C"] * 10, "y": [1.0, 20, 300] * 10}
    )
    rows["y"] += rows["id"]
    plot = ts.plot.boxplot(rows, "y", id="id", panels="test", per_page=2)
    first, last = plot.y_axis(shared=False)._pages()
    says = "The scale of the value axis differs between the {}."
    assert says.format("panels") in first.notes
    assert says.format("pictures") in last.notes
    assert says.format("panels") not in last.notes
