"""Events as dots: where each dot stands, its comparison, and the texts of its row."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import INK
from tabsummary.plot._layout import Layout
from tabsummary.plot._measure import plain
from tabsummary.plot.figure import WIDE

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
TWO = ["Placebo", "High dose"]
SMALL = {"id": "id", "by": "arm", "subject_data": pd.DataFrame(
    {"id": range(8), "arm": ["A", "B"] * 4})}  # fmt: skip
FEW = pd.DataFrame(
    {"id": [0, 1, 2, 3, 5], "term": ["Rash", "Rash", "Ache", "Rash", "Ache"]}
)


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def from_r(group, term, stat):
    return r_numbers()["effects", group, term, stat]


def draw(
    events=None, column="term", groups=TWO, *,
    compare="difference (ci)", reference="Placebo", favors=None, **more,
):  # fmt: skip
    more = {"at_least": "5%", "per_page": 500, **more}
    plot = ts.plot.dots(
        data("effects") if events is None else events, column, id="id", by="group",
        subject_data=data("people"), levels={"group": groups, **more.pop("levels", {})},
        **more,
    )  # fmt: skip
    return (
        plot.add_comparison(compare, reference=reference, favors=favors)
        if reference
        else plot
    )


def names(plot):
    """The rows from top to bottom."""
    return [*plot._spec.panels[0].y.names]


def at_rows(plot, panel, part="points"):
    """Of each mark: its row on the page, its group, and where it is on the x axis."""
    layout = Layout(plot._spec, plot._looks(), 72 * WIDE, None)
    rows, page, out = names(plot), layout.page(), {}
    for p in page.plots:
        ends = layout.row_ends[p.row] / layout.row_ends[p.row][-1]
        for m in (m for m in p.marks if (p.panel.name, m.part) == (panel, part)):
            for i, y in enumerate(m.y):
                row = int(np.searchsorted(ends, 1 - p.y.scale(y))) - 1
                value = m.x[i] if m.x2 is None else (m.x[i], m.x2[i])
                out[rows[row], m.group] = value
    return out


def percents(plot):
    return at_rows(plot, "percent" if len(plot._spec.panels) > 1 else "")


def column(plot, key):
    """The printed texts of one column, by row."""
    rows = names(plot)
    for p in plot._spec.panels:
        for c in p.columns:
            if c.key == key:
                return [(rows[round(a)], t) for a, t in zip(c.at, c.texts, strict=True)]
    raise AssertionError(key)


# ---- the numbers


def test_percents_are_those_of_r():
    here = percents(draw())
    assert len(here) == 2 * 22
    for (event, group), x in here.items():
        assert x == pytest.approx(from_r(group, event, "percent"))


@pytest.mark.parametrize("measure", ["difference", "risk ratio", "odds ratio"])
def test_effects_and_intervals_are_those_of_r(measure):
    plot = draw(compare=f"{measure} (ci)", groups=ARMS)
    if measure != "difference":
        plot = plot.x_axis(limits=(0.001, 1000), panel="effect")
    points, lines = (at_rows(plot, "effect", k) for k in ("points", "error_bars"))
    known = 0
    for (event, group), (low, high) in lines.items():
        found = low, points[event, group], high
        want = [from_r(group, event, measure + s) for s in (" low", "", " high")]
        assert found == pytest.approx(want, rel=1e-6, abs=1e-6)
        known += 1
    assert known >= 40


@pytest.mark.parametrize("measure", ["difference", "risk ratio", "odds ratio"])
def test_the_printed_effects_are_those_of_the_table(measure):
    study = ts.subject_data(data("people"), id="id", by="group",
                            levels={"group": ARMS})  # fmt: skip
    table = study.table(data("effects")).add_count("term", at_least="5%")
    table = table.add_comparison(f"{measure} (ci)", reference="Placebo")
    shown = re.sub(r"(?<=[(,]) +", " ", str(table)).replace("( ", "(")
    beside = [
        t for _, t in column(draw(compare=f"{measure} (ci)", groups=ARMS), "estimate")
    ]
    beside = [t for t in beside if "(" in t]
    assert len(beside) > 40 and all(t in shown for t in beside)


def test_numbers_and_results_hold_all_that_is_drawn():
    plot = draw(compare="risk ratio (ci)")
    rows = plot.numbers.set_index(["name", "group"])
    high = rows.xs("High dose", level="group")
    seen = at_rows(plot, "effect")
    for name in high.index:
        if np.isfinite(high.loc[name, "estimate"]):
            assert high.loc[name, "estimate"] == seen[name, "High dose"]
        assert high.loc[name, "n"] == from_r("High dose", name, "n")
    assert rows.xs("Placebo", level="group")["estimate"].isna().all()
    ratios = plot.results.query("statistic == 'risk ratio'").set_index("name")
    assert {*ratios["versus"]} == {"Placebo"}
    assert ratios["value"].tolist() == high["estimate"][ratios.index].tolist()
    assert dict(column(plot, "estimate")) == ratios["text"].to_dict()
    assert {*plot.results["statistic"]} == {
        "n", "N", "percent", "risk ratio", "risk ratio ci low", "risk ratio ci high",
    }  # fmt: skip


def test_the_method_and_the_level_of_the_interval():
    plot = draw(compare="difference (90% wald ci)")
    row = plot.numbers.query("group == 'High dose'").iloc[0]
    want = ts.stat.risk_difference(
        [row["n"], from_r("Placebo", row["name"], "n")], [72, 86],
        method="wald", confidence=0.9,
    )  # fmt: skip
    assert row["conf_low"] == pytest.approx(100 * want.conf_low)
    assert row["conf_high"] == pytest.approx(100 * want.conf_high)
    assert "90% CI for the difference: Wald interval." in plot.notes
    assert "(90% CI)" in texts(plot._layout_of(), "text_columns")
    ratio = draw(compare="risk ratio (ci)")
    assert "95% CI for the risk ratio: Wald interval on the log scale." in ratio.notes


def test_only_who_can_have_it():
    people = data("people")
    events = data("effects").merge(people[["id", "sex"]], on="id")
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        plot = draw(events, at_risk={"PRURITUS": {"sex": "M"}})
    men = people[(people.sex == "M") & (people.group == "Placebo")]["id"]
    ill = events[(events.term == "PRURITUS") & events.id.isin(men)]["id"].nunique()
    assert percents(plot)["PRURITUS", "Placebo"] == pytest.approx(100 * ill / len(men))
    legend = texts(plot._layout_of(), "legend")
    assert legend == ["Placebo (N = 86)", "High dose (N = 72)"]


def test_polars_and_subject_data_give_the_same():
    people = ts.subject_data(
        pl.from_pandas(data("people")), id="id", by="group", levels={"group": TWO}
    )
    events = pl.from_pandas(data("effects").drop(columns="group"))
    plot = people.plot.dots(events, "term", at_least="5%", per_page=500)
    plot = plot.add_comparison("difference (ci)", reference="Placebo")
    assert percents(plot) == percents(draw())
    assert isinstance(plot.numbers, pl.DataFrame)


# ---- the order


def test_the_largest_effect_is_at_the_top():
    values = [v for _, v in draw().numbers.query("group == 'High dose'")[
        ["name", "estimate"]].itertuples(index=False)]  # fmt: skip
    assert len(values) == 22 and values == sorted(values, reverse=True)
    up = draw(ascending=True).numbers.query("group == 'High dose'")["estimate"]
    assert up.is_monotonic_increasing
    by_name = names(draw(sort="alphabetical"))
    assert by_name == sorted(by_name)


def test_own_order_wins():
    mine = ["NAUSEA", "PRURITUS", "COUGH"]
    plot = draw(levels={"term": mine}, at_least=None)
    assert [n for n in names(plot) if n in mine] == mine
    alone = draw(reference=None, sort_by=["Placebo"])
    assert percents(alone) == percents(draw(reference=None, sort_by="Placebo"))


def test_events_stand_below_their_class():
    plot = draw(row_groups="class")
    of = data("effects").drop_duplicates("term").set_index("term")["class"]
    head, seen, last = None, 0, {}
    values = plot.numbers.query("group == 'High dose'").set_index("name")["estimate"]
    first = plot._spec.panels[0].columns[0]
    for name, bold, deep in zip(first.texts, first.bold, first.indent, strict=True):
        assert bold == (name in {*of}) and deep == (not bold)
        if bold:
            head = name
            continue
        assert of[name] == head and values[name] <= last.get(head, np.inf)
        last[head], seen = values[name], seen + 1
    assert seen == 22
    assert faults(plot._layout_of()) == []
    assert (name, "Placebo") in percents(plot) and (head, "Placebo") not in percents(
        plot)  # fmt: skip


# ---- what cannot be calculated


def test_an_event_of_one_group_has_no_ratio():
    plot = draw(compare="risk ratio (ci)", at_least=1)
    said = [t for _, t in column(plot, "estimate")]
    events = data("effects")[lambda d: d.group.isin(TWO)]
    who = events.groupby("term")["group"].agg(set)
    for group in TWO:
        assert said.count(f"only in {group}") == sum(v == {group} for v in who)
    page = plot._layout_of()
    (area,) = [p for p in page.plots if p.panel.name == "effect"]
    signs = {
        m.own["marker"]: area.x.scale(m.x[0]) for m in area.marks
        if m.part == "points" and "open" in m.own["marker"]
    }  # fmt: skip
    assert signs == {"open <": pytest.approx(0), "open >": pytest.approx(1)}
    note = "Open triangle = event in only one of the two groups, so there is no ratio."
    assert (
        note in plot.notes
        and note not in draw(compare="risk ratio (ci)", at_least="12%").notes
    )
    assert not any("Outside" in n for n in plot.notes)


def test_a_long_interval_ends_in_an_arrow():
    plot = draw().x_axis(limits=(None, 10), panel="effect")
    lines = at_rows(plot, "effect", "error_bars")
    beyond = 0
    for (event, group), (_, high) in lines.items():
        r = from_r(group, event, "difference high")
        assert high == pytest.approx(min(r, 10))
        beyond += r > 10
    page = plot._layout_of()
    assert len([m for m in page.marks if m.caps]) == beyond > 10
    assert "Arrow = the interval goes on beyond the axis." in plot.notes
    assert any("Outside the range" in n for n in plot.notes)


def test_no_events_at_all():
    for to in ("Placebo", None):
        plot = draw(data("effects").iloc[:0], at_least=None, reference=to)
        assert "No values" in texts(plot._layout_of(), "data_labels")
        assert faults(plot._layout_of()) == [] and len(plot.numbers) == 0


def test_groups_that_share_subjects_are_not_compared():
    plot = draw(groups=ARMS, total="All")
    assert "Not compared, because of common subjects: All and Placebo." in plot.notes
    assert {*plot.numbers.dropna(subset="estimate")["group"]} == {*ARMS[1:]}
    assert "All" in {g for _, g in percents(plot)}


# ---- what is seen


def test_without_a_comparison_there_is_one_plot():
    plot = draw(reference=None, groups=ARMS)
    page = plot._layout_of()
    assert len(page.plots) == 1 and "Difference" not in " ".join(texts(page))
    assert "estimate" not in plot.numbers.columns
    with pytest.raises(InputError, match="no column 'estimate'"):
        plot.text_columns("estimate")


def test_two_equal_percents_are_both_seen():
    """The first group is a full symbol on the larger open one of the second."""
    same = pd.DataFrame({"id": [0, 1], "term": ["Rash"] * 2})
    plot = ts.plot.dots(same, "term", **SMALL)
    marks = [m for m in plot._layout_of().plots[0].marks if m.part == "points"]
    assert [m.group for m in marks] == ["B", "A"]  # the last one lies on top
    assert marks[0].x == marks[1].x and marks[0].y == marks[1].y
    looks = [plot._looks().look("points", m.group, own=m.own) for m in marks]
    assert "open" in looks[0]["marker"] and "open" not in looks[1]["marker"]
    assert looks[0]["markersize"] > looks[1]["markersize"] + 1
    red = plot.group("B", color="red", marker="diamond")
    assert red._looks().look("points", "B", own=marks[0].own)["marker"] == "D"


@pytest.mark.parametrize("groups", [ARMS, [*ARMS, "All"]])
def test_more_groups_stand_above_each_other_in_their_order(groups):
    more = {"total": "All"} if "All" in groups else {}
    page = draw(groups=ARMS, at_least="8%", **more)._layout_of()
    area = page.plots[0]
    rows = {}
    for m in (m for m in area.marks if m.part == "points"):
        for y in m.y:
            at = area.at(0, y)[1]
            rows.setdefault(m.group, []).append(float(at))
    high = np.array([rows[g] for g in groups])
    assert (np.diff(high, axis=0) < -5.9).all()  # a symbol has 5 points
    # And the last of a row is above the first one of the next row.
    assert (high[-1][:-1] - high[0][1:] > 6).all()


def test_text_and_dots_of_a_row_have_one_height():
    for groups, more in ((TWO, {}), (ARMS, {}), (ARMS, {"row_groups": "class"})):
        page = draw(groups=groups, at_least="8%", **more)._layout_of()
        left, right = page.plots
        dots = {
            round(float(right.at(1, y)[1]), 2) for m in right.marks
            if m.part == "points" for y in m.y
        }  # fmt: skip
        cells = {
            round(float(t.corners[:, 1].mean()), 2) for t in page.texts
            if t.part == "text_columns" and t.x > right.left + right.wide
            and "(" in plain(t.line) and "CI" not in plain(t.line)
        }  # fmt: skip
        assert len(dots) == len(cells) > 5
        assert np.allclose(sorted(dots), sorted(cells), atol=1.5)
        assert left.bottom == right.bottom and left.high == right.high


def test_the_groups_of_the_figure_in_the_legend():
    assert texts(draw()._layout_of(), "legend") == [
        "Placebo (N = 86)", "High dose (N = 72)"
    ]  # fmt: skip
    alone = draw(reference=None).legend(visible=False)
    assert texts(alone._layout_of(), "legend") == []
    nobody = ts.plot.dots(FEW, "term", id="id", subject_data=SMALL["subject_data"])
    assert texts(nobody._layout_of(), "legend") == []
    assert "Percentages are of 8 subjects." in nobody.notes


def test_a_hidden_group_takes_its_comparison_with_it():
    plot = draw(groups=ARMS).group("Low dose", visible=False)
    for panel in ("percent", "effect"):
        assert "Low dose" not in {g for _, g in at_rows(plot, panel)}
    page = plot._layout_of()
    shown = [t for t in texts(page, "text_columns") if re.search(r"\d+\.\d \(", t)]
    assert len(shown) == 1 + plot.numbers["name"].nunique() - 1
    assert faults(page) == []


def test_the_name_of_a_column_is_no_heading():
    """``AEDECOD`` tells a reader nothing. A label does."""
    plain_ = ts.plot.dots(FEW, "term", **SMALL)
    assert "term" not in texts(plain_._layout_of())
    named = ts.plot.dots(FEW, "term", **SMALL, labels={"term": "Preferred term"})
    assert "Preferred term" in texts(named._layout_of(), "text_columns")


def test_the_axes_say_what_they_show():
    def label(**more):
        page = draw(**more)._layout_of()
        return " ".join(texts(page, "axis_labels"))

    assert label() == "Subjects (%) Difference to Placebo (percentage points)"
    assert (
        label(compare="risk ratio (ci)")
        == "Subjects (%) Risk ratio, High dose / Placebo"
    )
    many = label(compare="odds ratio (ci)", groups=ARMS)
    assert many == "Subjects (%) Odds ratio to Placebo"
    favors = label(favors=("Less with the drug", "More with the drug"))
    assert "Less with the drug" in favors and "More with the drug" in favors


def test_the_line_of_no_effect():
    def line(plot):
        lines = [s for s in plot._layout_of().strokes if s.part == "reflines"]
        right = plot._layout_of().plots[1]
        (one,) = lines  # none in the plot of the percents
        assert one.x == pytest.approx(float(right.at(0, 0)[0]))
        return one.look

    assert line(draw())["color"] == INK and line(draw())["linestyle"] == "solid"
    mine = line(draw().reflines(color="red", linestyle="dashed"))
    assert mine["color"] == "red" and mine["linestyle"] == "dashed"
    ratio = draw(compare="risk ratio (ci)")._layout_of()
    (one,) = [s for s in ratio.strokes if s.part == "reflines"]
    assert one.x == pytest.approx(float(ratio.plots[1].at(1, 0)[0]))
    with pytest.raises(InputError, match="reflines"):
        draw(reference=None).reflines(color="red")


@pytest.mark.parametrize("groups", [TWO, ARMS])
def test_the_percent_beside_each_dot(groups):
    bare = draw(groups=groups, at_least="8%")
    assert texts(bare._layout_of(), "data_labels") == []
    plot = bare.data_labels()
    page = plot._layout_of()
    rows = plot.numbers
    assert sorted(texts(page, "data_labels")) == sorted(
        f"{p:.1f}" for p in rows["percent"]
    )
    area = page.plots[0]
    spots = [
        area.at(x, y) for m in area.marks if m.part == "points"
        for x, y in zip(m.x, m.y, strict=True)
    ]  # fmt: skip
    for t in (t for t in page.texts if t.part == "data_labels"):
        low, high = t.corners.min(axis=0), t.corners.max(axis=0)
        off = [np.hypot(*np.maximum(0, np.maximum(low - s, s - high))) for s in spots]
        assert min(off) < 6.5
    assert faults(page) == []


def test_a_percent_near_zero_has_room_for_its_number():
    people = pd.DataFrame({"id": range(200), "arm": ["A", "B"] * 100})
    ids = [0, *range(1, 160, 2)]
    events = pd.DataFrame({"id": ids, "term": ["Rash"] * len(ids)})
    plot = ts.plot.dots(
        events, "term", id="id", by="arm", subject_data=people
    ).add_comparison("difference (ci)", reference="A")
    page = plot.data_labels()._layout_of()
    assert faults(page) == []
    area = page.plots[0]
    for t in (t for t in page.texts if t.part == "data_labels"):
        assert area.left - 2 <= t.corners[:, 0].min()
        assert t.corners[:, 0].max() <= area.left + area.wide + 8
    assert min(area.x.places) == 0


def test_columns_with_n_and_percent():
    plot = draw(at_least="8%")
    assert "n (%)" not in texts(plot._layout_of())
    plot = plot.text_columns("Placebo", "High dose", "estimate")
    shown = texts(plot._layout_of(), "text_columns")
    for row in plot.numbers.itertuples():
        assert f"{row.n} ({row.percent:.1f})" in shown
    assert shown.count("n (%)") == 2 and "(95% CI)" in shown
    assert faults(plot._layout_of()) == []
    beside = draw(row_groups="class", at_least="8%").text_columns("Placebo")
    assert faults(beside._layout_of()) == []
    assert "(95% CI)" not in texts(beside._layout_of())


def test_the_estimates_can_be_left_out():
    plot = draw().text_columns("estimate", visible=False)
    assert not any("CI" in t for t in texts(plot._layout_of(), "text_columns"))
    assert plot._layout_of().plots[0].wide > draw()._layout_of().plots[0].wide
    renamed = draw().text_columns({"estimate": "High dose minus placebo"})
    assert "High dose minus" in " ".join(texts(renamed._layout_of(), "text_columns"))


def test_each_of_the_two_axes_is_named():
    plot = draw().x_axis(limits=(0, 60), ticks="every 20", panel="percent")
    left, right = plot._layout_of().plots
    assert left.x.places == [0, 20, 40, 60] and right.x.scale.high < 55
    for call in (
        lambda p: p.x_axis(limits=(0, 60)), lambda p: p.x_axis(label="Percent"),
        lambda p: p.x_axis(ticks="every 10"), lambda p: p.add_refline(x=10),
        lambda p: p.add_text("Here", x=1, y="NAUSEA"),
    ):  # fmt: skip
        with pytest.raises(InputError, match=r"panel='percent' or panel='effect'"):
            call(draw())
    both = draw().x_axis(visible=False)._layout_of()
    assert texts(both, "tick_labels") == []
    alone = draw(reference=None).x_axis(limits=(0, 60))
    assert alone._layout_of().plots[0].x.scale.high == 60


def test_a_narrow_figure_puts_the_plots_below_each_other():
    page = draw(at_least="8%").layout(width=3.5)._layout_of()
    assert [p.column for p in page.plots] == [0, 0] and faults(page) == []
    shown = texts(page, "text_columns")
    assert shown.count("DIZZINESS") == 2  # each plot has the names of its rows


@pytest.mark.parametrize("groups", [1, 2, 3, 8, 12])
@pytest.mark.parametrize("more", [{}, {"comma": True}, {"size": 5}, {"size": 12}])
def test_long_names(groups, more):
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
    plot = ts.plot.dots(events, "term", id="id", by="arm", subject_data=people)
    if groups > 1:
        plot = plot.add_comparison("risk ratio (ci)", reference=f"{long} 0")
    plot = plot.font(fontsize=more.get("size", 8))
    plot = plot.formats(decimal_mark=",") if "comma" in more else plot
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize("loc", ["right", "left", "top", "bottom"])
def test_the_places_of_the_legend(loc):
    assert faults(draw().legend(loc)._layout_of()) == []


def test_a_height_without_room_is_told():
    plot = draw(at_least=None)
    with pytest.raises(InputError, match=r"Write \.layout\(height=([\d.]+)\)") as told:
        plot.layout(height=4)._layout_of()
    high = float(re.search(r"height=([\d.]+)", str(told.value))[1])
    assert faults(plot.layout(height=high)._layout_of()) == []


def test_many_events_stand_on_pages_with_the_same_axes():
    plot = draw(row_groups="class", at_least=None, per_page=9)
    pages = plot._pages()
    assert len(pages) > 2
    classes = data("effects").drop_duplicates("term").set_index("term")["class"]
    seen = []
    for page in pages:
        rows = names(page)
        assert len(rows) <= 9 and rows[0] in set(classes)  # the class comes again
        assert rows[-1] not in set(classes)
        head = ""
        for name in rows:
            head = name if name in set(classes) else head
            assert name == head or classes[name] == head
        seen += [r for r in rows if r not in set(classes)]
    first, last = pages[0]._layout_of(), pages[-1]._layout_of()
    for a, b in zip(first.plots, last.plots, strict=True):
        assert (a.x.scale.low, a.x.scale.high) == (b.x.scale.low, b.x.scale.high)
    assert texts(first, "legend") == texts(last, "legend")
    whole = draw(row_groups="class", at_least=None, per_page=500)
    assert len(whole._pages()) == 1
    assert seen == [r for r in names(whole) if r not in set(classes)]
    for name in ("numbers", "results"):
        pd.testing.assert_frame_equal(getattr(plot, name), getattr(whole, name))
    # Without a word: pages of nearly the same length, none longer than 20 rows.
    count = [len(names(p)) for p in draw(at_least=None, per_page=None)._pages()]
    assert max(count) <= 20 and max(count) - min(count) < len(count)
    with pytest.raises(InputError, match="per_page=: write a number of rows"):
        draw(per_page=0)


def test_every_page_fits_into_a_report(tmp_path):
    import tabreport as tr

    rng = np.random.default_rng(8)
    people = pd.DataFrame(
        {"id": range(90), "arm": [f"Dose {i % 4}" for i in range(90)]}
    )
    events = pd.DataFrame(
        [(i, f"Side effect {k}") for i in range(90) for k in range(45)
         if rng.random() < 0.3], columns=["id", "term"],
    )  # fmt: skip
    plot = ts.plot.dots(events, "term", id="id", by="arm", subject_data=people)
    report = tr.Report(plot).title("Figure 14.3.1", "A title", "Safety")
    for i in range(5):
        report = report.add_footnote(f"Note {i}: how the numbers were made.")
    report.page(orientation="landscape", fontsize=9).save(tmp_path / "one.pdf")


# ---- what is wrong is said


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"compare": "hazard ratio (ci)"}, "'hazard ratio .ci.' is no comparison"),
        ({"reference": "Nobody"}, "there is no group 'Nobody'"),
        ({"sort": "effect"}, "the largest effect stands first"),
        ({"favors": "better"}, "two texts"),
        ({"compare": "difference (wold ci)"}, "method"),
        ({"compare": "difference (120% ci)"}, "confidence"),
        ({"compare": "difference"}, r'write "difference \(ci\)"'),
        ({"row_groups": "term"}, "twice"),
        ({"at_least": 0.05}, "at_least"),
    ],
)
def test_a_wrong_word_is_an_error(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_without_all_subjects_there_is_no_percent():
    with pytest.raises(InputError, match="subject_data="):
        ts.plot.dots(data("effects"), "term", id="id", by="group")


def test_a_part_of_the_comparison_needs_one():
    alone = draw(reference=None)
    with pytest.raises(InputError, match=r"error_bars\(\): .*add_comparison"):
        alone.error_bars(color="red")
    with pytest.raises(InputError, match="no y axis"):
        alone.y_axis(label="x")


def test_the_number_of_a_dot_outside_the_axis_does_not_stand_in_the_next_plot():
    plot = draw().data_labels()
    all_of_them = texts(plot._layout_of(), "data_labels")
    short = plot.x_axis(limits=(0, 10), panel="percent")
    beyond = [f"{v:.1f}" for v in plot.numbers["percent"] if v > 10]
    assert beyond and set(beyond) <= set(all_of_them)
    assert not set(beyond) & set(texts(short._layout_of(), "data_labels"))


def test_no_line_goes_through_the_words_no_values():
    page = draw(at_least="100%")._layout_of()
    assert texts(page).count("No values") == 2
    assert not faults(page)
    assert not [s for s in page.strokes if s.part == "reflines"]
