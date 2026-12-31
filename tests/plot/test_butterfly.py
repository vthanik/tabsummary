"""Butterfly: lengths of the bars at both sides against R."""

from __future__ import annotations

import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r
from matplotlib.colors import to_hex
from reading import check_readable, drawn, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot._colors import styles
from tabsummary._old_plot._levels import SEVERITY

TWO = ["Placebo", "High dose"]
LEVELS = ["MILD", "MODERATE", "SEVERE"]


def draw(events=None, column="term", groups=TWO, **more):
    more = {"out_of": data("people"), "id": "id", "by": "group", **more}
    levels = {"group": groups} if groups else {}
    return ts.plot.butterfly(
        data("effects") if events is None else events, column,
        levels=levels | more.pop("levels", {}), **more,
    )  # fmt: skip


def names(page):
    """The height of each row, from the names between the plots."""
    return {
        t.xy[1]: t.get_text().replace("\n", " ")
        for t in page.axes[1].texts
        if t.xy[0] == 0 and t.xy[1] > 1
    }


def bars(plot, groups=TWO):
    """By event and group: the parts of each bar, from 0 outwards."""
    out = {}
    for page in plot.pages:
        drawn(page)
        rows = names(page)
        for ax, group in zip(page.axes, groups, strict=True):
            for bar in ax.patches:
                y = bar.get_y() + bar.get_height() / 2
                (event,) = [v for k, v in rows.items() if abs(k - y) < 1e-6]
                out.setdefault((event, group), []).append(
                    (bar.get_x(), bar.get_width(), to_hex(bar.get_facecolor()).upper())
                )
    return out


def test_lengths_are_the_percents_of_r():
    plot = draw(at_least="5%")
    found = bars(plot)
    assert len({event for event, _ in found}) == 22
    color = {name: look.fill for name, look in styles(TWO).items()}
    for (event, group), parts in found.items():
        ((start, width, fill),) = parts
        assert start == 0
        assert width == pytest.approx(from_r("effects", group, event, "percent"))
        assert fill == color[group]


def test_nobody_has_no_bar_but_a_number():
    plot = draw(at_least="5%")
    n = plot.numbers.pivot(index="name", columns="group", values="n")
    none = [(e, g) for g in TWO for e in n.index[n[g] == 0]]
    assert none
    found = bars(plot)
    assert not any(key in found for key in none)
    assert sum(t == "0.0" for p in plot.pages for t in words(p)) == len(none)


def test_the_two_sides_are_turned_and_equal():
    plot = draw(at_least="5%")
    for page in plot.pages:
        left, right = page.axes
        drawn(page)
        assert left.xaxis_inverted() and not right.xaxis_inverted()
        assert sorted(left.get_xlim()) == list(right.get_xlim())
        assert right.get_xlim() == plot.pages[0].axes[1].get_xlim()
        a, b = left.get_position(), right.get_position()
        assert a.x1 < b.x0
        assert a.width == pytest.approx(b.width, abs=1e-3)
        assert left.get_title(loc="right") == "Placebo (N = 86)"
        assert right.get_title(loc="left") == "High dose (N = 72)"
        assert left.get_xlabel() == right.get_xlabel() == "Subjects (%)"
        assert [t.get_text() for t in left.get_xticklabels()] == [
            t.get_text() for t in right.get_xticklabels()
        ]


def test_numbers_stand_at_the_ends_of_the_bars():
    plot = draw(at_least="5%", per_page=100)
    (page,) = plot.pages
    renderer = drawn(page)
    found = bars(plot)
    rows = names(page)
    for ax, group in zip(page.axes, TWO, strict=True):
        texts = [t for t in ax.texts if t.get_text().replace(".", "").isdigit()]
        assert len(texts) == 22
        for text in texts:
            event = rows[text.xy[1]]
            size = found.get((event, group), [(0, 0, "")])[0][1]
            assert text.get_text() == f"{size + 1e-9:.1f}"
            box = text.get_window_extent(renderer)
            end = ax.transData.transform((size, 0))[0]
            gap = end - box.x1 if group == "Placebo" else box.x0 - end
            assert 0 < gap < 8
    assert not [t for t in words(draw(numbers=False).pages[0]) if t.count(".") == 1
                and t.replace(".", "").isdigit()]  # fmt: skip


def test_parts_are_the_worst_of_each_subject_in_r():
    plot = draw(at_least="5%", stack="severity", levels={"severity": LEVELS})
    size = data("people")["group"].value_counts()
    found = bars(plot)
    found_colors = []
    for (event, group), parts in found.items():
        want = [from_r("effects", group, event, k.lower()) for k in LEVELS]
        assert [round(w * size[group] / 100) for _, w, _ in parts] == [
            n for n in want if n
        ]
        end = 0
        for start, width, fill in parts:
            assert start == pytest.approx(end)
            end = start + width
            found_colors.append(fill)
        assert end == pytest.approx(from_r("effects", group, event, "percent"))
    assert len(set(found_colors)) == 3
    dark = [SEVERITY[name.lower()] for name in LEVELS]
    assert [v for _, _, v in max(found.values(), key=len)] == dark
    text = words(plot.pages[0])
    assert all(level in text for level in LEVELS)
    check_readable(plot)


def test_numbers_instead_of_percent():
    plot = draw(at_least="5%", stats="n")
    for (event, group), ((_, width, _),) in bars(plot).items():
        assert width == from_r("effects", group, event, "n")
    assert plot.pages[0].axes[0].get_xlabel() == "Number of subjects"


def test_the_most_frequent_stands_on_top_and_other_orders():
    first = lambda plot: list(names(plot.pages[0]).values())  # noqa: E731
    plot = draw(at_least="5%")
    n = plot.numbers.pivot(index="name", columns="group", values="n").sum(axis=1)
    shown = [n[e] for e in first(plot)]
    assert shown == sorted(shown, reverse=True)
    names_ = first(draw(at_least="5%", sort="alphabet"))
    assert names_ == sorted(names_)


def test_pages_have_equal_axes_and_all_rows():
    plot = draw(at_least=2)
    count = plot.numbers["name"].nunique()
    assert count > 40
    each = [len(names(p)) for p in plot.pages]
    assert sum(each) == count
    assert max(each) <= 20 and max(each) - min(each) <= len(each)
    assert len({p.axes[1].get_xlim() for p in plot.pages}) == 1
    check_readable(plot)
    assert len(draw(at_least=2, per_page=7).pages) == -(-count // 7)
    with pytest.raises(InputError, match="per_page="):
        draw(per_page=0)


def test_any_column_of_the_subjects():
    people = data("people")
    people["old"] = pd.cut(people["age"], [0, 65, 80, 120], right=False).astype(str)
    plot = draw(people, "old", groups=["F", "M"], by="sex", out_of=None, id="id")
    want = pd.crosstab(people["old"], people["sex"], normalize="columns") * 100
    for (name, group), ((_, width, _),) in bars(plot, ["F", "M"]).items():
        assert width == pytest.approx(want.loc[name, group])


def test_there_are_two_sides():
    with pytest.raises(InputError, match=r"group has 3 groups\. Choose two, levels="):
        draw(groups=ARMS)
    with pytest.raises(InputError, match="group has 1 group"):
        draw(groups=["Placebo"])
    with pytest.raises(InputError, match="write by="):
        draw(groups=None, by=None)


def test_bars_start_at_0():
    for axis in ({"min": 5}, {"scale": "log"}):
        with pytest.raises(InputError, match="must start at 0"):
            draw(x_axis=axis)
    with pytest.raises(InputError, match="reverse"):
        draw(x_axis={"reverse": True})
    plot = draw(at_least="5%", x_axis={"max": 20}, x_lines={5: "5 percent"})
    over = sum(p[0][1] > 20 for p in bars(plot).values())
    assert over > 1
    assert f"{over} bars extend beyond the axis range." in plot.notes
    check_readable(plot)


def test_errors_name_the_right_word():
    with pytest.raises(InputError, match=r"stack=:"):
        draw(stack=True)
    with pytest.raises(InputError, match="term is listed twice"):
        draw(stack="term")
    with pytest.raises(InputError, match="stack=: the order of severity"):
        ends = data("effects").assign(severity=lambda d: d["severity"].str[:2])
        draw(ends, stack="severity")
    with pytest.raises(InputError, match="stats"):
        draw(stats="mean")


@pytest.mark.parametrize(
    "more",
    [
        {},
        {"stack": "severity", "legend": "right", "levels": {"severity": LEVELS}},
        {"size": (3.8, 5), "at_least": "10%"},
        {"decimal_mark": ","},
    ],
)
def test_readable_with_long_names(more):
    events, people = data("effects"), data("people")
    events["term"] = "A long name of a side effect of several lines " + events["term"]
    long = {
        g: f"{g} with a name that does not fit in one line of the page" for g in TWO
    }
    people["group"] = people["group"].map(long)
    events["group"] = events["group"].map(long)
    plot = draw(
        events, groups=list(long.values()), out_of=people, **{"at_least": "5%", **more}
    )
    check_readable(plot)


@pytest.mark.parametrize("rows", [0, 1])
def test_nearly_no_data(rows):
    plot = draw(data("effects").query("group == 'High dose'").iloc[:rows])
    check_readable(plot)
    assert len(bars(plot)) == rows
    assert ("No values" in words(plot.pages[0])) == (rows == 0)


def test_the_same_with_polars_and_from_subject_data():
    want = draw().numbers
    people = ts.subject_data(data("people"), id="id", by="group", levels={"group": TWO})
    other = people.plot.butterfly(data("effects"), "term").numbers
    pd.testing.assert_frame_equal(want, other)
    events = pl.from_pandas(data("effects"))
    some = draw(events, out_of=pl.from_pandas(data("people"))).numbers
    assert some["percent"].to_list() == want["percent"].tolist()


def test_alt_text():
    alt = draw(at_least="5%").alt
    assert "22 lines, Placebo at the left and High dose at the right" in alt
    assert "158 subjects" in alt


@pytest.mark.parametrize("names", [LEVELS, ["Grade 1", "Grade 2", "Grade 3"]])
def test_the_order_and_colors_of_severity_are_known(names):
    events = data("effects")
    events["severity"] = events["severity"].map(dict(zip(LEVELS, names, strict=True)))
    plot = draw(events, at_least="5%", stack="severity")
    said = draw(events, at_least="5%", stack="severity", levels={"severity": names})
    assert bars(plot) == bars(said)
    worst = [f for _, _, f in max(bars(plot).values(), key=len)]
    assert worst == [*SEVERITY.values()][1:4]
    mine = draw(events, stack="severity", colors={names[0]: "#123456"})
    assert "#123456" in {f for v in bars(mine).values() for _, _, f in v}
    with pytest.raises(InputError, match="colors="):
        draw(events, stack="severity", colors={"Nobody": "#123456"})


@pytest.mark.parametrize(
    "more",
    [{}, {"total": True}, {"pool": {"Any": ["Low dose", "High dose"]}}],
)
def test_help_for_more_than_two_groups_works(more):
    import re

    with pytest.raises(InputError, match="there are two sides") as error:
        draw(groups=ARMS, at_least="8%", **more)
    says = str(error.value)
    assert ("Leave out" in says) == bool(more)
    ways = [eval(v) for v in re.findall(r"levels=(\{.*?\})(?=[.,] )", says + " ")]
    assert len(ways) == 2
    for levels in ways:
        draw(groups=None, at_least="8%", levels=levels)
    with pytest.raises(InputError, match=r"Leave out total="):
        draw(total=True)


def test_the_help_uses_the_values_of_the_data():
    import re

    named = {"group": {"None": "Placebo", "Any": ["Low dose"], "Most": "High dose"}}
    with pytest.raises(InputError, match="there are two sides") as error:
        draw(groups=None, at_least="8%", levels=named)
    ways = re.findall(r"levels=(\{.*?\})(?=[.,] )", str(error.value) + " ")
    first, second = (draw(groups=None, at_least="8%", levels=eval(v)) for v in ways)
    assert set(first.numbers["group"]) == {"None", "Most"}
    assert set(second.numbers["group"]) == {"None", "Others"}
