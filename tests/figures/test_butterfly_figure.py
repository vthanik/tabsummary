"""Butterfly: the lengths of the bars on both sides against R."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts
from matplotlib.colors import to_hex

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import styles
from tabsummary.plot._levels import SEVERITY
from tabsummary.plot._measure import plain

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
TWO = ["Placebo", "High dose"]
LEVELS = ["MILD", "MODERATE", "SEVERE"]


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def from_r(group, term, stat):
    return r_numbers()["effects", group, term, stat]


def draw(events=None, column="term", groups=TWO, **more):
    more = {"subject_data": data("people"), "id": "id", "by": "group", **more}
    levels = {"group": groups} if groups else {}
    return ts.plot.butterfly(
        data("effects") if events is None else events, column,
        levels=levels | more.pop("levels", {}), **more,
    )  # fmt: skip


def layouts(plot):
    """The layout of each picture."""
    return [page._layout_of() for page in plot._pages()]


def rows_of(page):
    return page.plots[0].panel.y.names


def bars(plot, groups=TWO):
    """By event and group: the parts of each bar, from 0 outwards."""
    out, looks = {}, plot._looks()
    for page in layouts(plot):
        for area, group in zip(page.plots, groups, strict=True):
            for m in (m for m in area.panel.marks if m.part == "bars"):
                look = looks.look("bars", m.group, own=m.own)
                fill = to_hex(look["color"]).upper()
                for a, b, y, y2 in zip(m.x, m.x2, m.y, m.y2, strict=True):
                    event = rows_of(page)[round((y + y2) / 2)]
                    part = (float(a), float(b - a), fill)
                    out.setdefault((event, group), []).append(part)
    return out


# ---- the numbers


def test_lengths_are_the_percents_of_r():
    plot = draw(at_least="5%")
    found = bars(plot)
    assert len({event for event, _ in found}) == 22
    color = {name: look.fill.upper() for name, look in styles(TWO).items()}
    for (event, group), ((start, width, fill),) in found.items():
        assert start == 0
        assert width == pytest.approx(from_r(group, event, "percent"))
        assert fill == color[group]


def test_numbers_and_results_hold_the_counts_of_r():
    plot = draw(at_least="5%")
    assert list(plot.numbers) == ["name", "group", "part", "n", "N", "percent"]
    for row in plot.numbers.query("n > 0").itertuples():
        assert row.n == from_r(row.group, row.name, "n")
    results = plot.results.set_index(["name", "group", "statistic"])
    row = results.loc["PRURITUS", "High dose", "percent"]
    assert row["value"] == pytest.approx(from_r("High dose", "PRURITUS", "percent"))
    assert row["text"] == f"{row['value']:.1f}"
    assert {*plot.results["statistic"]} == {"n", "N", "percent"}


def test_no_bar_for_nobody_but_a_number():
    plot = draw(at_least="5%")
    n = plot.numbers.pivot(index="name", columns="group", values="n")
    none = [(e, g) for g in TWO for e in n.index[n[g] == 0]]
    assert none
    assert not any(key in bars(plot) for key in none)
    zeros = [t for p in layouts(plot) for t in texts(p, "data_labels") if t == "0.0"]
    assert len(zeros) == len(none)


def test_parts_are_the_worst_of_each_subject_in_r():
    plot = draw(at_least="5%", stack="severity", levels={"severity": LEVELS})
    size = data("people")["group"].value_counts()
    found, fills = bars(plot), set()
    for (event, group), parts in found.items():
        want = [from_r(group, event, k.lower()) for k in LEVELS]
        assert [round(w * size[group] / 100) for _, w, _ in parts] == [
            n for n in want if n
        ]
        end = 0
        for start, width, fill in parts:
            assert start == pytest.approx(end)
            end = start + width
            fills.add(fill)
        assert end == pytest.approx(from_r(group, event, "percent"))
    assert fills == {SEVERITY[name.lower()].upper() for name in LEVELS}
    page = plot._layout_of()
    assert texts(page, "legend") == ["severity", *LEVELS]
    assert faults(page) == []


def test_numbers_instead_of_percent():
    plot = draw(at_least="5%", stats="n")
    for (event, group), ((_, width, _),) in bars(plot).items():
        assert width == from_r(group, event, "n")
    page = plot._layout_of()
    assert texts(page, "axis_labels") == ["Number of subjects"] * 2
    most = str(plot.numbers["n"].max())
    assert most in [t for p in layouts(plot) for t in texts(p, "data_labels")]


def test_any_column_of_the_subjects():
    people = data("people")
    people["old"] = pd.cut(people["age"], [0, 65, 80, 120], right=False).astype(str)
    plot = draw(people, "old", groups=["F", "M"], by="sex", subject_data=None)
    want = pd.crosstab(people["old"], people["sex"], normalize="columns") * 100
    found = bars(plot, ["F", "M"])
    assert len(found) == 6
    for (name, group), ((_, width, _),) in found.items():
        assert width == pytest.approx(want.loc[name, group])


def test_the_same_with_polars_and_from_subject_data():
    want = draw().numbers
    people = ts.subject_data(data("people"), id="id", by="group", levels={"group": TWO})
    other = people.plot.butterfly(data("effects"), "term").numbers
    pd.testing.assert_frame_equal(want, other)
    events = pl.from_pandas(data("effects"))
    some = draw(events, subject_data=pl.from_pandas(data("people"))).numbers
    assert isinstance(some, pl.DataFrame)
    assert some["percent"].to_list() == want["percent"].tolist()


# ---- the picture


def test_the_two_sides_are_mirrored_and_equal():
    plot = draw(at_least="5%", labels={"term": "Adverse event"})
    first = plot._layout_of().plots[1].x.scale
    for page in layouts(plot):
        left, right = page.plots
        assert left.x.scale.reverse and not right.x.scale.reverse
        assert left.x.scale.low == right.x.scale.low == 0
        assert left.x.scale.high == right.x.scale.high == first.high
        assert left.x.texts == right.x.texts
        assert left.wide == pytest.approx(right.wide)
        heads = {plain(t.line): t for t in page.texts if t.part == "panel_labels"}
        low, high = heads["Placebo (N = 86)"], heads["High dose (N = 72)"]
        assert low.corners[:, 0].max() == pytest.approx(left.left + left.wide, abs=0.5)
        assert high.corners[:, 0].min() == pytest.approx(right.left, abs=0.5)
        (title,) = [t for t in page.texts if plain(t.line) == "Adverse event"]
        assert low.y == high.y == pytest.approx(title.y, abs=0.1)
        assert texts(page, "axis_labels") == ["Subjects (%)"] * 2
        for name in (t for t in page.texts if t.part == "text_columns"):
            box = name.corners
            assert box[:, 0].min() > left.left + left.wide
            assert box[:, 0].max() < right.left


@pytest.mark.parametrize("long", [False, True])
def test_numbers_and_names_stand_at_their_bars(long):
    events = data("effects")
    if long:
        first = events["term"] == "PRURITUS"
        events.loc[first, "term"] = "PRURITUS " + "OF MANY WORDS " * 6
    plot = draw(events, at_least="10%")
    page = plot._layout_of()
    found, thick = bars(plot), set()
    for area, group in zip(page.plots, TWO, strict=True):
        marks = [m for m in area.marks if m.part == "bars"]
        thick |= {round(float(v), 3) for m in marks for v in (m.y2 - m.y)}
        numbers = [t for t in page.texts
                   if t.part == "data_labels" and t.panel == group]  # fmt: skip
        assert len(numbers) == len(rows_of(page))
        numbers.sort(key=lambda t: -t.y)
        for event, text in zip(rows_of(page), numbers, strict=True):
            size = found.get((event, group), [(0, 0, "")])[0][1]
            assert plain(text.line) == f"{size + 1e-9:.1f}"
            end = area.left + area.wide * float(area.x.scale(size))
            box = text.corners[:, 0]
            gap = end - box.max() if group == "Placebo" else box.min() - end
            assert 0 < gap < 8
    assert len(thick) == 1  # also in a row whose name has several lines
    assert faults(page) == []
    assert texts(plot.data_labels(visible=False)._layout_of(), "data_labels") == []


def test_the_most_frequent_stands_on_top_and_other_orders():
    plot = draw(at_least="5%")
    n = plot.numbers.groupby("name", sort=False)["n"].sum()
    shown = [n[e] for page in layouts(plot) for e in rows_of(page)]
    assert shown == sorted(shown, reverse=True)
    names = rows_of(draw(at_least="5%", sort="alphabetical")._layout_of())
    assert list(names) == sorted(names)


def test_pages_have_equal_axes_and_all_rows():
    plot = draw(at_least=2)
    count = plot.numbers["name"].nunique()
    assert count > 40
    each = [len(rows_of(p)) for p in layouts(plot)]
    assert sum(each) == count
    assert max(each) <= 20 and max(each) - min(each) <= len(each)
    assert len({p.plots[1].x.scale.high for p in layouts(plot)}) == 1
    assert all(faults(p) == [] for p in layouts(plot))
    assert len(layouts(draw(at_least=2, per_page=7))) == -(-count // 7)
    for wrong in (0, 2.5, "7"):
        with pytest.raises(InputError, match="per_page=: write a number of rows"):
            draw(per_page=wrong)


def test_pages_go_to_several_pictures_or_into_a_report(tmp_path):
    plot = draw(at_least="10%", per_page=6)
    plot.save(tmp_path / "a_{page}.png", dpi=50)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a_1.png", "a_2.png"]
    tr = pytest.importorskip("tabreport")
    tr.Report(plot).title("Side effects").save(tmp_path / "b.pdf")
    text = (tmp_path / "b.pdf").read_bytes()
    assert len(re.findall(rb"/Type /Page\b", text)) == 2


def test_bars_start_at_0():
    plot = draw(at_least="5%")
    with pytest.raises(InputError, match="0"):
        plot.x_axis(limits=(5, None))._layout_of()
    with pytest.raises(InputError, match="bars start at 0"):
        plot.x_axis(scale="log")._layout_of()
    with pytest.raises(InputError, match="opposite directions already"):
        plot.x_axis(reverse=True)
    short = plot.x_axis(limits=(0, 20)).add_refline(x=5, label="5 percent")
    assert "Outside the range of the axes: a part of the bars." in short.notes
    page = short._layout_of()
    assert [p.x.scale.high for p in page.plots] == [20, 20]
    assert "5 percent" in texts(page, "reflines")
    assert faults(page) == []


def test_no_line_goes_through_a_number():
    page = draw(at_least="5%").add_refline(x=4)._layout_of()
    crossed = 0
    for area in page.plots:
        (line,) = [s for s in page.strokes if s.part == "reflines"
                   and area.left < s.x < area.left + area.wide]  # fmt: skip
        for t in (t for t in page.texts if t.part == "data_labels"):
            low, high = t.corners[:, 0].min(), t.corners[:, 0].max()
            assert not low < line.x < high
            crossed += min(abs(line.x - low), abs(line.x - high)) < 4
    assert crossed > 2
    assert faults(page) == []


def test_a_color_for_a_side_and_for_a_severity():
    plot = draw(at_least="5%").group("Placebo", color="#123456")
    fills = {g: {f for (_, h), v in bars(plot).items() if h == g for *_, f in v}
             for g in TWO}  # fmt: skip
    assert fills["Placebo"] == {"#123456"} and "#123456" not in fills["High dose"]
    parts = draw(stack="severity", at_least="5%").group("SEVERE", color="#123456")
    assert "#123456" in {f for v in bars(parts).values() for *_, f in v}


@pytest.mark.parametrize("names", [LEVELS, ["Grade 1", "Grade 2", "Grade 3"]])
def test_the_order_and_colors_of_severity_are_known(names):
    events = data("effects")
    events["severity"] = events["severity"].map(dict(zip(LEVELS, names, strict=True)))
    plot = draw(events, at_least="5%", stack="severity")
    said = draw(events, at_least="5%", stack="severity", levels={"severity": names})
    assert bars(plot) == bars(said)
    worst = [f for _, _, f in max(bars(plot).values(), key=len)]
    assert worst == [v.upper() for v in [*SEVERITY.values()][1:4]]


def test_alt_text():
    alt = draw(at_least="5%").alt
    assert "22 rows, Placebo at the left and High dose at the right" in alt
    assert "158 subjects" in alt


# ---- errors


def test_there_are_two_sides():
    with pytest.raises(InputError, match=r"group has 3 groups\. Choose two, levels="):
        draw(groups=ARMS)
    with pytest.raises(InputError, match="group has 1 group"):
        draw(groups=["Placebo"])
    with pytest.raises(InputError, match="write by="):
        draw(groups=None, by=None)


@pytest.mark.parametrize(
    "more",
    [{}, {"levels": {"group": and_joined(ARMS, "Any", ARMS[1:])}}],
)
def test_help_for_more_than_two_groups_works(more):
    said = {"levels": {"group": ARMS}, **more}
    study = ts.subject_data(data("people"), id="id", by="group", **said)
    with pytest.raises(InputError, match="there are two sides") as error:
        study.plot.butterfly(data("effects"), "term", at_least="8%")
    says = str(error.value)
    assert ("Leave out" in says) == bool(more)
    ways = [eval(v) for v in re.findall(r"levels=(\{.*?\})(?=[.,] )", says + " ")]
    assert len(ways) == 2
    for levels in ways:
        draw(groups=None, at_least="8%", levels=levels)


def test_the_help_uses_the_values_of_the_data():
    named = {"group": {"None": "Placebo", "Any": ["Low dose"], "Most": "High dose"}}
    with pytest.raises(InputError, match="there are two sides") as error:
        draw(groups=None, at_least="8%", levels=named)
    ways = re.findall(r"levels=(\{.*?\})(?=[.,] )", str(error.value) + " ")
    first, second = (draw(groups=None, at_least="8%", levels=eval(v)) for v in ways)
    assert set(first.numbers["group"]) == {"None", "Most"}
    assert set(second.numbers["group"]) == {"None", "Others"}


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


# ---- other data


@pytest.mark.parametrize("rows", [0, 1])
def test_nearly_no_data(rows):
    plot = draw(data("effects").query("group == 'High dose'").iloc[:rows])
    page = plot._layout_of()
    assert faults(page) == []
    assert len(bars(plot)) == rows
    assert ("No values" in texts(page)) == (rows == 0)


def test_missing_events_have_a_row():
    events = data("effects")
    events.loc[events["term"] == "PRURITUS", "term"] = None
    names = rows_of(draw(events, at_least="10%")._layout_of())
    assert "Missing" in names


@pytest.mark.parametrize(
    ("width", "letters"),
    [("89mm", 5), ("89mm", 7), ("100mm", 12), ("18cm", 5), ("18cm", 12)],
)
@pytest.mark.parametrize("more", [{}, {"stack": "severity"}])
def test_long_names_on_every_page(more, width, letters):
    events, people = data("effects"), data("people")
    events["term"] = "A long name of a side effect of several lines " + events["term"]
    long = {
        g: f"{g} with a name that does not fit in one line of the page" for g in TWO
    }
    people["group"] = people["group"].map(long)
    events["group"] = events["group"].map(long)
    plot = draw(
        events, groups=list(long.values()), subject_data=people, at_least="10%", **more
    )
    plot = plot.layout(width=width).font(fontsize=letters)
    page = plot._layout_of()
    assert faults(page) == []
    assert np.ptp([p.wide for p in page.plots]) < 0.01
