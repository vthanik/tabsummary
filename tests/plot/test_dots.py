"""Side effects: symbols and intervals against the names of their rows."""

from __future__ import annotations

import re
import warnings

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r, has_r
from matplotlib.colors import to_hex
from reading import check_readable, drawn, words

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary._old_plot._colors import INK, styles

TWO = ["Placebo", "High dose"]


def draw(events=None, column="term", groups=TWO, **more):
    more = {"compare": "Placebo", "at_least": "5%", **more}
    return ts.plot.dots(
        data("effects") if events is None else events, column, id="id", by="group",
        out_of=data("people"), levels={"group": groups, **more.pop("levels", {})},
        **more,
    )  # fmt: skip


def names(ax):
    """The height of each row, from the names left of the plot."""
    return {
        t.xy[1]: t.get_text().replace("\n", " ")
        for t in ax.texts
        if t.xy[0] == 0 and t.xy[1] > 1
    }


def near(rows, y):
    at = min(rows, key=lambda v: abs(v - y))
    assert abs(at - y) < 12
    return rows[at]


def percents(plot, groups=TWO):
    """By event and group: where the symbols stand."""
    out = {}
    for page in plot.pages:
        ax = page.axes[0]
        rows = names(ax)
        color = {look.line: name for name, look in styles(groups).items()}
        for line in ax.lines:
            if (line.get_gid() or "").startswith("tip-"):
                (x,), (y,) = line.get_data()
                name = color[to_hex(line.get_color()).upper()]
                out[near(rows, y), name] = x
    return out


def effects(plot, groups=TWO):
    """By event and group: estimate, low, high as drawn."""
    color = {look.line: name for name, look in styles(groups).items()}
    if len(groups) == 2:
        color[INK] = groups[1]
    points, lines = {}, {}
    for page in plot.pages:
        rows = names(page.axes[0])
        for line in page.axes[1].lines:
            x, y = line.get_data()
            if to_hex(line.get_color()).upper() not in color or len(set(y)) > 1:
                continue
            if x[0] != x[0]:
                continue  # an estimate beyond the axis is hidden
            if y[0] in (0, 1) and len(y) == 2:
                continue  # the line of no effect
            key = near(rows, y[0]), color[to_hex(line.get_color()).upper()]
            if len(x) == 2:
                lines[key] = tuple(x)
            elif line.get_marker() not in ("<", ">"):
                points[key] = x[0]
    return {k: (v, *lines.get(k, (np.nan, np.nan))) for k, v in points.items()}


def test_percents_are_the_ones_of_r():
    here = percents(draw())
    assert len(here) == 2 * 22
    for (event, group), x in here.items():
        assert x == pytest.approx(from_r("effects", group, event, "percent"))


@pytest.mark.parametrize("measure", ["difference", "risk ratio", "odds ratio"])
def test_effects_and_intervals_are_the_ones_of_r(measure):
    plot = draw(measure=measure, groups=ARMS, effect_axis={"max": 1000, "min": 0.001}
                if measure != "difference" else None)  # fmt: skip
    here = effects(plot, ARMS)
    known = 0
    for (event, group), three in here.items():
        assert has_r("effects", group, event, measure)
        r = [
            from_r("effects", group, event, measure + s) for s in ("", " low", " high")
        ]
        assert three == pytest.approx(r, rel=1e-6, abs=1e-6)
        known += 1
    assert known >= 40


def test_text_beside_is_the_one_of_the_table():
    plot = draw()
    table = str(
        ts.counts(
            data("effects"), "term", id="id", by="group", out_of=data("people"),
            levels={"group": TWO}, at_least="5%",
        ).compare("Placebo")
    )  # fmt: skip
    texts = [t.get_text() for page in plot.pages for t in page.axes[1].texts]
    beside = [t for t in texts if "(" in t]
    beside = [t.replace("\N{MINUS SIGN}", "-") for t in beside if "CI" not in t]
    assert len(beside) == 22
    table = re.sub(r"(?<=[(,]) +", " ", table).replace("( ", "(")
    assert all(t in table for t in beside)


def test_largest_effect_stands_on_top():
    here = effects(draw())
    order = [
        name
        for page in draw().pages
        for _, name in sorted(names(page.axes[0]).items(), reverse=True)
    ]
    values = [
        here[name, "High dose"][0] for name in order if (name, "High dose") in here
    ]
    assert len(values) == 22
    assert values == sorted(values, reverse=True)


def test_own_order_wins():
    mine = ["NAUSEA", "PRURITUS", "COUGH"]
    plot = draw(levels={"term": mine}, at_least=None)
    rows = names(plot.pages[0].axes[0])
    shown = [name for _, name in sorted(rows.items(), reverse=True) if name in mine]
    assert shown == mine


def test_event_of_one_group_only_has_no_ratio():
    plot = draw(measure="risk ratio", at_least=1)
    said = [t.get_text() for p in plot.pages for t in p.axes[1].texts]
    events = data("effects")[lambda d: d.group.isin(TWO)]
    who = events.groupby("term")["group"].agg(set)
    assert said.count("only in High dose") == sum(v == {"High dose"} for v in who)
    assert said.count("only in Placebo") == sum(v == {"Placebo"} for v in who)
    assert any(n.startswith("Open triangle = ") for n in plot.notes)


def test_long_intervals_end_in_an_arrow():
    plot = draw(effect_axis={"max": 10})
    for (event, group), (_, _, high) in effects(plot).items():
        r = from_r("effects", group, event, "difference high")
        assert high == pytest.approx(min(r, 10))
    shown = set(names(plot.pages[0].axes[0]).values())
    beyond = [
        event for event in shown
        if from_r("effects", "High dose", event, "difference high") > 10
    ]  # fmt: skip
    arrows = [x for x in plot.pages[0].axes[1].lines if x.get_marker() == ">"]
    assert len(arrows) == len(beyond) > 10
    assert any("outside the axis range" in n for n in plot.notes)
    assert "Arrow = interval extends beyond the axis range." in plot.notes


def test_classes_are_headings_and_come_again_on_the_next_page():
    plot = draw(heading="class", per_page=5)
    assert len(plot.pages) == 5
    events = data("effects").drop_duplicates("term").set_index("term")["class"]
    for page in plot.pages:
        rows = [n for _, n in sorted(names(page.axes[0]).items(), reverse=True)]
        head = None
        assert rows[0] in set(events)
        for name in rows:
            if name in set(events):
                head = name
            else:
                assert events[name] == head
    check_readable(plot)


def test_only_who_can_have_it():
    people = data("people")
    events = data("effects").merge(people[["id", "sex"]], on="id")
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        plot = draw(events, at_risk={"PRURITUS": {"sex": "M"}})
    men = people[(people.sex == "M") & (people.group == "Placebo")]["id"]
    ill = events[(events.term == "PRURITUS") & events.id.isin(men)]["id"].nunique()
    want = 100 * ill / len(men)
    assert percents(plot)["PRURITUS", "Placebo"] == pytest.approx(want)


def test_without_a_comparison_there_is_one_plot():
    plot = draw(compare=None, groups=ARMS)
    assert len(plot.pages[0].axes) == 1
    assert "Difference" not in " ".join(words(plot.pages[0]))


def test_polars_and_subject_data_give_the_same():
    people = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": TWO}
    )
    events = pl.from_pandas(data("effects").drop(columns="group"))
    plot = people.plot.dots(events, "term", compare="Placebo", at_least="5%")
    assert percents(plot) == percents(draw())


@pytest.mark.parametrize("groups", [1, 2, 3, 8])
@pytest.mark.parametrize("more", [{}, {"legend": "right"}, {"decimal_mark": ","}])
def test_readable_with_long_names(groups, more):
    rng = np.random.default_rng(3)
    long = "Group with a long name number"
    people = pd.DataFrame(
        [(f"{g}-{i}", f"{long} {g}") for g in range(groups) for i in range(20)],
        columns=["id", "arm"],
    )
    events = pd.DataFrame(
        [(s, f"A side effect with an extraordinarily long name, number {k}")
         for s in people["id"] for k in range(4) if rng.random() < 0.2],
        columns=["id", "term"],
    )  # fmt: skip
    if groups > 1:
        more = {**more, "compare": f"{long} 0", "measure": "risk ratio"}
    check_readable(
        ts.plot.dots(events, "term", id="id", by="arm", out_of=people, **more)
    )


def test_no_events_at_all():
    plot = draw(data("effects").iloc[:0], at_least=None)
    drawn(plot.pages[0])
    assert "No events" in words(plot.pages[0])


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"measure": "hazard ratio"}, "measure"),
        ({"compare": "Nobody"}, "Nobody"),
        ({"compare": None, "sort": "effect"}, "needs compare="),
        ({"compare": None, "effect_axis": {"max": 3}}, "needs compare="),
        ({"compare": None, "method": "wald"}, "method= needs compare="),
        ({"compare": None, "measure": "risk ratio"}, "measure= needs compare="),
        ({"compare": None, "confidence": 0.9}, "confidence= needs compare="),
        ({"sort": ["effect", "alphabet"]}, '"effect" stands alone'),
        ({"heading": "term"}, "twice"),
        ({"at_least": 0.05}, "at_least"),
        ({"per_page": 0}, "per_page"),
        ({"panels": "sex"}, "no meaning"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_without_all_subjects_there_is_no_percent():
    with pytest.raises(InputError, match="out_of="):
        ts.plot.dots(data("effects"), "term", id="id", by="group")


def test_the_words_in_brackets_stay_together():
    plot = draw()
    label = plot.pages[0].axes[1].get_xlabel()
    assert label.split("\n") == ["Difference to Placebo", "(percentage points)"]


def test_a_list_of_orders():
    by_list = draw(compare=None, sort=["Placebo"])
    assert percents(by_list) == percents(draw(compare=None, sort="Placebo"))
    first = [*draw(sort=["effect"]).numbers["event"]]
    assert first == [*draw(sort="effect").numbers["event"]]


def test_the_name_of_a_column_is_no_heading():
    """``AEDECOD`` tells a reader nothing. A label does."""
    events, said = _small()
    assert "term" not in words(ts.plot.dots(events, "term", **said).pages[0])
    named = ts.plot.dots(events, "term", **said, labels={"term": "Preferred term"})
    assert "Preferred term" in words(named.pages[0])
    pair = ts.plot.butterfly(events, "term", **said)
    assert "term" not in words(pair.pages[0])


def _small():
    people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
    events = pd.DataFrame(
        {"id": [0, 1, 2, 3, 5], "term": ["Rash", "Rash", "Ache", "Rash", "Ache"]}
    )
    return events, {"id": "id", "by": "arm", "out_of": people}


# ---- percents in words, the line of no effect, rows without room


def _near(plot, name, sign="%"):
    """The text beside the dot of each row, by group color."""
    ax = plot.pages[0].axes[0]
    entries = plot.pages[0].sections[0].entries
    mine = next(e.look["color"] for e in entries if e.label.startswith(name))
    return [
        t for t in ax.texts if t.get_text().endswith(sign) and t.get_color() == mine
    ]


@pytest.mark.parametrize("groups", [TWO, ARMS])
def test_the_percent_beside_each_dot(groups):
    plot = draw(groups=groups, percents="beside", at_least="8%", per_page=60)
    rows = plot.numbers
    for group in groups:
        want = [f"{p:.1f}%" for p in rows[rows["group"] == group]["percent"]]
        found = _near(plot, group)
        assert [t.get_text() for t in found] == want
        assert [t.xy[0] for t in found] == rows[rows["group"] == group][
            "percent"
        ].tolist()
    check_readable(plot)


def test_columns_with_n_and_percent():
    plot = draw(percents="columns", at_least="8%")
    shown = words(plot.pages[0])
    for row in plot.numbers.itertuples():
        assert f"{row.n} ({row.percent:.1f})" in shown
    assert "Placebo\nn (%)" in shown and "High dose\nn (%)" in shown
    check_readable(plot)
    check_readable(draw(percents="columns", heading="class", at_least="8%"))
    with pytest.raises(InputError, match="percents"):
        draw(percents="left")


def test_the_line_of_no_effect():
    def line(**more):
        ax = draw(**more).pages[0].axes[1]
        return next(v for v in ax.lines if list(v.get_xdata()) == [0, 0])

    assert line().get_color() == INK
    mine = line(effect_line={"color": "red", "line_type": "dashed"})
    assert mine.get_color() == "red" and mine.get_linestyle() == "--"
    with pytest.raises(InputError, match="effect_line=: 'colour' is not known"):
        draw(effect_line={"colour": "red"})
    with pytest.raises(InputError, match="effect_line= needs compare="):
        draw(compare=None, effect_line={"color": "red"})


def test_rows_without_room_are_told():
    with pytest.warns(SummaryWarning, match=r"size=: .* rows need a height of") as told:
        draw(at_least=None, per_page=60, size=(8, 4))
    height = float(re.search(r"size=\(8, ([\d.]+)\)", str(told[0].message))[1])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check_readable(draw(at_least=None, per_page=60, size=(8, height)))
        draw(size=(8, 6))
