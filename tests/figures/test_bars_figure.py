"""Bars: how long each one is, where it stands, and the number at it."""

from __future__ import annotations

from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import and_joined, faults, texts
from matplotlib.colors import to_hex
from random_two import faults_of, random_bars
from scipy.stats import chi2_contingency, fisher_exact

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._layout import Key
from tabsummary.plot._levels import SEVERITY
from tabsummary.plot._paint import drawn as painted
from tabsummary.plot._paint import fill_look
from tabsummary.stat import shares

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
SIZE = {"Placebo": 86, "Low dose": 96, "High dose": 72}
AGES = ["below 65", "65 to 74", "75 and more"]
BAD = ["MILD", "MODERATE", "SEVERE"]


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def from_r(group, term, stat):
    return r_numbers()["effects", group, term, stat]


def people():
    table = data("people")
    cut = pd.cut(table["age"], [0, 64, 74, 120], labels=AGES).astype(object)
    return table.assign(ages=cut)


def ages(table=None, **more):
    more = {"by": "group", "levels": {"group": ARMS, "ages": AGES}, **more}
    more = {"one_row_per_subject": "id" not in more, **more}
    return ts.plot.bars(people() if table is None else table, "ages", **more)


def effects(table=None, **more):
    more = {"at_least": "8%", "levels": {"group": ARMS}, **more}
    return ts.plot.bars(
        data("effects") if table is None else table, "term",
        **{"id": "id", "by": "group", "subject_data": people(), **more},
    )  # fmt: skip


def of_part(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def drawn(plot, panel=0):
    """Each bar: its category, its group or part, where it starts and ends."""
    page = plot._layout_of().plots[panel]
    level = page.y.axis.kind == "names"
    names = (page.y if level else page.x).axis.names
    out = []
    for m in (m for m in page.marks if m.part == "bars"):
        middle = (m.y + m.y2) / 2 if level else (m.x + m.x2) / 2
        ends = (m.x, m.x2) if level else (m.y, m.y2)
        for at, a, b in zip(middle, *ends, strict=True):
            out.append((names[round(at)], m.group, float(a), float(b), float(at)))
    return out


def share(group, age):
    table = people()
    inside = table[table["group"] == group]
    return 100 * (inside["ages"] == age).sum() / len(inside)


# ---- the length of the bars


def test_upright_bars_are_the_percents_and_start_at_zero():
    plot = ages()
    assert plot._layout_of().plots[0].x.texts == AGES
    seen = {(name, group): end for name, group, _, end, _ in drawn(plot)}
    assert seen == {(a, g): pytest.approx(share(g, a)) for a in AGES for g in ARMS}
    assert {start for _, _, start, _, _ in drawn(plot)} == {0}


def test_horizontal_bars_are_the_percents_of_r():
    plot, seen = effects(), 0
    for term, group, start, end, _ in drawn(plot):
        assert start == 0
        assert end == pytest.approx(from_r(group, term, "percent"))
        seen += 1
    assert seen > 35
    first = [b for b in drawn(plot) if b[0] == drawn(plot)[0][0]]
    assert [b[1] for b in sorted(first, key=lambda b: b[4])] == ARMS
    page = plot._layout_of().plots[0]
    at = page.at(0, np.arange(3))[1]
    assert at[0] > at[1] > at[2]  # the first name is at the top


@pytest.mark.parametrize("horizontal", [True, False])
def test_intervals_are_those_of_r_and_stand_in_the_middle_of_their_bar(horizontal):
    plot = effects(horizontal=horizontal, at_least="12%").error_bars()
    page, seen = plot._layout_of().plots[0], 0
    names = (page.y if horizontal else page.x).axis.names
    middle = {(name, group): at for name, group, _, _, at in drawn(plot)}
    for m in of_part(plot, "error_bars"):
        at, low, high = (m.y, m.x, m.x2) if horizontal else (m.x, m.y, m.y2)
        for x, a, b in zip(at, low, high, strict=True):
            term = names[round(x)]
            assert a == pytest.approx(from_r(m.group, term, "percent low"), abs=1e-6)
            assert b == pytest.approx(from_r(m.group, term, "percent high"), abs=1e-6)
            if (term, m.group) in middle:
                assert x == pytest.approx(middle[term, m.group])
                seen += 1
    assert seen >= 20
    assert "Error bars = 95% CI for the percentage (Wilson)." in plot.notes
    assert not any("Error bars" in n for n in effects().notes)


@pytest.mark.parametrize("method", ["exact", "wald", "wilson"])
def test_the_method_of_the_interval(method):
    plot = ages(percent_ci=method, confidence=0.9).error_bars()
    n = (people()["group"] == "Placebo") & (people()["ages"] == AGES[0])
    right = shares.proportion(int(n.sum()), 86, method, 0.9)
    m = next(m for m in of_part(plot, "error_bars") if m.group == "Placebo")
    assert [m.y[0], m.y2[0]] == pytest.approx([100 * right.conf_low,
                                               100 * right.conf_high])  # fmt: skip
    name = shares.SHARE_INTERVALS[method][0]
    assert f"Error bars = 90% CI for the percentage ({name})." in plot.notes


@pytest.mark.parametrize("method", ["", "exact ", "wald "])
def test_the_level_and_the_method_stand_in_the_word_as_in_a_table(method):
    more = {"percent_ci": method.strip()} if method else {}
    want = ages(confidence=0.9, **more).error_bars()
    for word in ("percent", "%"):
        plot = ages(stats=f"{word} (90% {method}ci)")
        assert plot._bytes("svg") == want._bytes("svg")
        pd.testing.assert_frame_equal(plot.results, want.results)
        pd.testing.assert_frame_equal(plot.numbers, want.numbers)
    plain = ages(stats="percent (ci)")
    assert plain._bytes("svg") == ages().error_bars()._bytes("svg")
    assert not of_part(plain.error_bars(visible=False), "error_bars")


def test_an_interval_without_length_is_left_out():
    all_of = pd.DataFrame({"a": ["x"] * 9 + ["y"], "g": ["1"] * 5 + ["2"] * 5})
    plot = ts.plot.bars(
        all_of, "a", one_row_per_subject=True, by="g", percent_ci="wald"
    ).error_bars()
    assert [m.group for m in of_part(plot, "error_bars")] == ["2"]
    assert faults(plot._layout_of()) == []


def test_the_axis_is_longer_while_the_intervals_are_shown():
    plot = ages()
    ends = [p._layout_of().plots[0].y.scale.high for p in (plot, plot.error_bars())]
    assert ends[0] < ends[1]
    assert (
        plot.error_bars().error_bars(visible=False)._layout_of().plots[0].y.scale.high
        == ends[0]
    )


def test_parts_stand_on_each_other_up_to_100():
    plot = ages(stack=True)
    page = plot._layout_of()
    ticks = ["Placebo\n(N = 86)", "Low dose\n(N = 96)", "High dose\n(N = 72)"]
    assert page.plots[0].x.texts == ticks
    for group in ARMS:
        bars = sorted((b for b in drawn(plot) if b[0] == group), key=lambda b: b[2])
        assert [b[1] for b in bars] == AGES
        ends = np.cumsum([share(group, a) for a in AGES])
        assert [b[3] for b in bars] == pytest.approx(ends)
        assert [b[2] for b in bars] == pytest.approx([0, *ends[:-1]])
    assert page.plots[0].y.scale.high == 100
    lying = ages(stack=True, horizontal=True)._layout_of()
    assert "Placebo (N = 86)" in texts(lying, "tick_labels")


def test_each_subject_counts_at_its_worst():
    plot = effects(stack="severity", panels="group")
    headings = texts(plot._layout_of(), "panel_labels")
    assert headings == [t for g in ARMS for t in (g, f"N = {SIZE[g]}")]
    seen = 0
    for i, group in enumerate(ARMS):
        ends = {}
        for term, part, start, end, _ in drawn(plot, i):
            n = from_r(group, term, part.lower())
            assert end - start == pytest.approx(100 * n / SIZE[group])
            assert start == pytest.approx(ends.get(term, 0.0))
            ends[term] = end
            seen += 1
        for term, end in ends.items():
            assert end == pytest.approx(from_r(group, term, "percent"))
    assert seen > 50
    for m in of_part(plot, "bars"):
        assert m.own["color"] == SEVERITY[m.group.lower()]


def test_groups_side_by_side_each_in_parts():
    plot = effects(stack="severity", at_least="14%", horizontal=False)
    parts = plot.numbers.groupby(["name", "group"])["percent"].sum()
    whole = effects(at_least="14%").numbers.set_index(["name", "group"])["percent"]
    pd.testing.assert_series_equal(parts.sort_index(), whole.sort_index())
    tops = {}
    for term, group, _, end, _ in drawn(plot):
        tops[term, group] = max(end, tops.get((term, group), 0))
    assert tops == {k: pytest.approx(v) for k, v in whole.items() if v}
    legend = texts(plot._layout_of(), "legend")
    assert legend == [
        *(f"{g} (N = {SIZE[g]})" for g in ARMS), "severity", *BAD
    ]  # fmt: skip


def fills(plot, group):
    looks = plot._looks()
    return [
        to_hex(fill_look(looks.look("bars", m.group, own=m.own))["facecolor"])
        for m in of_part(plot, "bars") if m.group == group
    ]  # fmt: skip


def test_the_shades_of_a_group_follow_its_color():
    plot = effects(stack="severity", at_least="14%", horizontal=False)
    for color in ("red", "#ff0000"):
        light, middle, full = fills(plot.group("Low dose", color=color), "Low dose")
        assert full == "#ff0000"
        assert light[1:3] > middle[1:3] or light[3:] > middle[3:] > full[3:]
    kinds = data("effects").assign(kind=lambda d: d["id"].str[-1].isin([*"02468"]))
    kinds["kind"] = kinds["kind"].map({True: "even", False: "odd"})
    plot = effects(kinds, stack="kind", at_least="14%",
                   levels={"group": ARMS, "kind": ["even", "odd"]})  # fmt: skip
    assert fills(plot, "Placebo")[-1] == "#ffffff"  # no order of severity


def test_the_color_of_a_part():
    plot = effects(stack="severity", panels="group").group("SEVERE", color="black")
    looks = plot._looks()
    assert looks.look("bars", "SEVERE", own={"color": "red"})["color"] == "black"
    alone = effects(stack="severity", by=None).group("MILD", hatch="//")
    assert faults(alone._layout_of()) == []


def test_missing_values_are_a_white_part():
    table = people()
    table.loc[table.index % 5 == 0, "ages"] = None
    plot = ages(table, stack=True)
    (white,) = [m for m in of_part(plot, "bars") if m.group == "Missing"]
    assert white.own["color"] == "#FFFFFF"
    assert white.y2 == pytest.approx([100] * 3)


def test_subjects_without_a_row_are_told():
    table = people()
    some = table[table.index % 4 > 0]
    plot = ages(some, stack=True, id="id", subject_data=table)
    lost = len(table) - len(some)
    assert f"Remainder of the bar = {lost} subjects with missing ages." in plot.notes
    assert max(b[3] for b in drawn(plot)) < 100


def test_numbers_of_subjects():
    plot = ages(stats="n", stack=True, horizontal=True)
    assert sum(b[3] - b[2] for b in drawn(plot)) == len(people())
    page = plot._layout_of()
    assert "Number of subjects" in texts(page, "axis_labels")
    assert {str(round(b[3] - b[2])) for b in drawn(plot)} <= {*texts(page)}


def test_a_white_part_can_be_seen_in_the_legend():
    """Its bars have an edge, so its patch in the legend has the same one."""
    from matplotlib.patches import Rectangle

    table = data("effects")
    table.loc[table["severity"] == "MILD", "severity"] = None
    plot = effects(table, stack="severity", panels="group")
    painter = painted(plot._layout_of(), plot._looks())
    keys = [
        artist for artist in painter.figure.findobj(Rectangle)
        if isinstance(painter.pieces.get(artist.get_gid(), (None,))[0], Key)
    ]  # fmt: skip
    white = [k for k in keys if to_hex(k.get_facecolor()) == "#ffffff"]
    assert len(keys) == 3 and len(white) == 1
    assert white[0].get_edgecolor()[3] == 1 and white[0].get_linewidth() > 0


def test_the_axis_of_the_categories_names_the_column():
    """As in a box plot: "Rash" needs no "term" below it, but 3 needs a name."""

    def name(column, **more):
        table = pd.DataFrame({"term": ["Rash", "Ache"], "stage": [3, 4]})
        plot = ts.plot.bars(table, column, one_row_per_subject=True, **more)
        return plot._spec.panels[0].x.label

    assert name("term") == "" and name("stage") == "stage"
    assert name("term", labels={"term": "Adverse event"}) == "Adverse event"
    assert name("stage", labels={"stage": ""}) == ""


def test_the_patches_of_a_legend_in_small_letters_do_not_touch():
    from matplotlib.patches import Rectangle

    plot = effects(stack="severity").font(fontsize=5)
    painter = painted(plot._layout_of(), plot._looks())
    boxes = [
        artist.get_bbox() for artist in painter.figure.findobj(Rectangle)
        if isinstance(painter.pieces.get(artist.get_gid(), (None,))[0], Key)
    ]  # fmt: skip
    rows = sorted({(round(b.y0, 3), round(b.y1, 3)) for b in boxes})
    assert len(rows) == 2 and rows[1][0] - rows[0][1] > 1.5


# ---- order


def test_stages_stand_in_the_order_of_roman_numerals():
    table = pd.DataFrame({"stage": ["IV"] * 4 + ["II"] * 3 + ["IIIB", "IIIA", "I"]})
    order = (
        ts.plot.bars(table, "stage", one_row_per_subject=True).numbers["name"].tolist()
    )
    assert order == ["I", "II", "IIIA", "IIIB", "IV"]


def test_a_known_order_goes_before_the_most_frequent():
    found = ["PD"] * 5 + ["SD"] * 4 + ["CR"] + ["PR"] * 3
    plot = ts.plot.bars(pd.DataFrame({"best": found}), "best", one_row_per_subject=True)
    assert plot.numbers["name"].tolist() == ["CR", "PR", "SD", "PD"]
    weeks = ["Week 12"] * 5 + ["Week 4"] * 2 + ["Week 8"]
    plot = ts.plot.bars(
        pd.DataFrame({"visit": weeks}), "visit", one_row_per_subject=True
    )
    assert plot.numbers["name"].tolist() == ["Week 4", "Week 8", "Week 12"]
    grades = pd.DataFrame({"g": [3] * 5 + [1] * 2 + [2]})
    assert ts.plot.bars(grades, "g", one_row_per_subject=True).numbers[
        "name"
    ].tolist() == ["1", "2", "3"]
    plot = ts.plot.bars(grades, "g", one_row_per_subject=True, sort="frequency")
    assert plot.numbers["name"].tolist() == ["3", "1", "2"]
    colors = pd.DataFrame({"c": ["red"] * 2 + ["blue"] * 3})
    assert ts.plot.bars(colors, "c", one_row_per_subject=True).numbers[
        "name"
    ].tolist() == ["blue", "red"]
    ordered = pd.DataFrame({"c": pd.Categorical([*"abb"], ["b", "a", "c"])})
    assert ts.plot.bars(ordered, "c", one_row_per_subject=True).numbers[
        "name"
    ].tolist() == ["b", "a", "c"]


def test_sort_and_its_direction():
    counts = effects(sort_by="Placebo", ascending=True).numbers
    placebo = counts.loc[counts["group"] == "Placebo", "percent"]
    assert placebo.is_monotonic_increasing
    by_name = effects(sort="alphabetical").numbers["name"]
    assert [*dict.fromkeys(by_name)] == sorted({*by_name}, key=str.casefold)


@pytest.mark.parametrize("horizontal", [True, False])
def test_the_bars_of_a_category_touch_and_do_not_overlap(horizontal):
    marks = of_part(ages(horizontal=horizontal), "bars")
    ends = [(m.y, m.y2) if horizontal else (m.x, m.x2) for m in marks]
    for (_, end), (start, _) in pairwise(ends):
        assert np.allclose(end, start)
    assert np.all(ends[-1][1][:-1] < ends[0][0][1:])  # a gap before the next one


# ---- the numbers at the bars


def labels(plot, panel=0):
    page = plot._layout_of()
    name = page.plots[panel].panel.name
    return [t for t in page.texts if t.part == "data_labels" and t.panel == name]


def test_the_number_stands_on_its_bar():
    plot = ages()
    page = plot._layout_of().plots[0]
    tops = [page.at(b[4], b[3]) for b in drawn(plot)]
    found = labels(plot)
    assert len(found) == 9
    for text in found:
        x, y = text.corners.mean(axis=0)[0], text.corners[:, 1].min()
        near = min(range(9), key=lambda i: abs(tops[i][0] - x))
        assert abs(tops[near][0] - x) < 0.6 and 0 < y - tops[near][1] < 4
        assert "".join(r.text for r in text.line) == f"{drawn(plot)[near][3]:.1f}"
    assert labels(plot.data_labels(visible=False)) == []
    assert len(labels(plot.group("Placebo", visible=False))) == 6


def test_the_number_stands_beyond_the_interval_and_below_a_bracket():
    plot = (
        ages()
        .add_comparison("p-value", reference=ARMS[0])
        .error_bars()
        .add_bracket("Placebo", "High dose")
    )
    page = plot._layout_of()
    first = page.plots[0]
    ends = [first.at(x, y) for m in of_part(plot, "error_bars")
            for x, y in zip(m.x2, m.y2, strict=True)]  # fmt: skip
    for text in (t for t in labels(plot) if "p" not in t.line[0].text):
        x, y = text.corners.mean(axis=0)[0], text.corners[:, 1].min()
        _, top = min(ends, key=lambda e: abs(e[0] - x))
        assert 0 < y - top < 4
    assert faults(page) == []
    lines = [s for s in page.strokes if s.part == "brackets" and s.y == s.y2]
    assert len(lines) == 3
    for s in lines:
        for text in labels(plot):
            box = text.corners
            if box[:, 0].max() > s.x and box[:, 0].min() < s.x2:
                assert box[:, 1].max() < s.y or box[:, 1].min() > s.y


def test_numbers_turn_and_then_go_if_the_bars_get_thin():
    plot = effects(at_least="10%", horizontal=False)
    assert {t.rotation for t in labels(plot)} == {90}
    assert faults(plot._layout_of()) == []
    thin = effects(at_least="4%", horizontal=False)
    assert labels(thin) == []
    assert "The bars are too thin to be labeled." in thin.notes


def test_every_part_has_its_number_or_is_counted():
    plot = effects(stack="severity", panels="group")
    page, inside, bars = plot._layout_of(), 0, 0
    for i in range(3):
        rows = {}
        for term, _, a, b, _ in drawn(plot, i):
            rows.setdefault(term, []).append((a, b))
        bars += sum(len(v) for v in rows.values() if len(v) > 1)
        names = {r.name for r in plot.numbers.itertuples() if r.group == ARMS[i]}
        inside += len(labels(plot, i)) - len(names)
    assert f"{bars - inside} segments are too small to be labeled." in plot.notes
    assert faults(page) == []


def test_numbers_can_be_read_on_a_dark_part():
    plot = ages(stack=True).group(AGES[0], color="black").group(AGES[1], color="white")
    ink = {t.font.color for t in labels(plot)}
    assert "#FFFFFF" in ink and len(ink) == 2
    hatched = ages(stack=True).bars(hatch="//")._layout_of()
    assert sum(b.part == "data_labels" for b in hatched.boxes) == 9


def test_a_bar_beyond_the_axis_is_told_and_keeps_its_number():
    plot = ages().y_axis(limits=(0, 30))
    assert "Outside the range of the axes: a part of the bars." in plot.notes
    assert len(labels(plot)) == 9
    assert faults(plot._layout_of()) == []


# ---- upright or horizontal, panels, legend


def test_names_decide_the_direction():
    def level(plot):
        return plot._layout_of().plots[0].y.axis.kind == "names"

    assert not level(ages()) and level(effects())
    assert level(ages(horizontal=True)) and not level(effects(horizontal=False))
    assert not level(ages(stack=True))


def test_a_few_bars_do_not_get_wide():
    plot = ages(people().query("group == 'Placebo'"), by=None).layout(width=12)
    page = plot._layout_of().plots[0]
    for m in page.marks:
        if m.part == "bars":
            wide = page.at(m.x2, 0)[0] - page.at(m.x, 0)[0]
            assert (wide <= 42.01).all()


def test_a_line_shown_in_one_panel_is_counted_in_all():
    who, table = people(), data("effects")
    plot = effects(panels="sex", at_least="12%")
    for i, sex in enumerate("FM"):
        seen = {(term, group): end for term, group, _, end, _ in drawn(plot, i)}
        for term in plot.numbers["name"].unique():
            for g in ARMS:
                ids = who.loc[(who["sex"] == sex) & (who["group"] == g), "id"]
                hit = table.loc[table["term"] == term, "id"]
                percent = 100 * ids.isin(hit).mean()
                assert seen.get((term, g), 0) == pytest.approx(percent)
    sizes = who.groupby(["sex", "group"]).size()
    lines = [f"N = {', '.join(str(sizes[s, g]) for g in ARMS)}" for s in "FM"]
    page = plot._layout_of()
    assert texts(page, "panel_labels") == ["F", lines[0], "M", lines[1]]
    note = "N = number of subjects in each group, in the order of the legend."
    assert note in plot.notes and "Placebo" in texts(page, "legend")


def test_a_panel_without_any_event_has_zeros():
    who = people()
    women = data("effects").merge(who[["id", "sex"]])
    sizes = who.groupby(["sex", "group"]).size()
    for some in (women[women["sex"] == "F"], women[women["term"] == "HEADACHE"]):
        plot = effects(some.drop(columns="sex"), panels="sex", at_least=None)
        assert set(plot.numbers["panel"]) == {"F", "M"}
        for row in plot.numbers.itertuples():
            assert sizes[row.panel, row.group] == row.N
        assert (plot.numbers["n"] == 0).any()


def test_a_panel_for_each_group_also_for_a_whole():
    levels = {"group": and_joined(ARMS, "Any dose", ARMS[1:]), "ages": AGES}
    plot = ages(panels="group", total="All", levels=levels)
    page = plot._layout_of()
    names = [p.panel.name for p in page.plots]
    assert sorted(names) == sorted([*ARMS, "Any dose", "All"])
    assert "N = 254" in texts(page, "panel_labels")
    assert texts(page, "legend") == []
    with pytest.raises(InputError, match="Leave out panels="):
        ages(panels="group").add_comparison("p-value", reference=ARMS[0])


def test_the_legend_shows_the_number_that_is_100_percent():
    plot = effects(denominator="with_record")
    whole = plot.numbers.groupby("group")["N"].max()
    assert whole["Placebo"] < 86
    legend = texts(plot._layout_of(), "legend")
    assert legend == [f"{g} (N = {whole[g]})" for g in ARMS]
    alone = effects(by=None)
    assert "Percentages are of 254 subjects." in alone.notes


def test_notes_have_the_words_of_the_figure():
    plot = effects(stack="severity", labels={"severity": "Severity"})
    assert "Each subject is counted at the highest severity." in plot.notes
    assert "Bars with at least 8% in any group are shown." in plot.notes
    assert not any(" row" in note for note in [*plot.notes, *effects().notes])


# ---- numbers below the bars


def test_rows_below_the_bars():
    plot = ages().axis_table("n", "n/N", "n (%)")
    page = plot._layout_of()
    shown = texts(page, "axis_table")
    assert {"Number of subjects", "n/N", "n (%)"} <= {*shown}
    for row in plot.numbers.itertuples():
        assert f"{row.n}/{row.N}" in shown
        assert f"{row.n} ({row.percent:.1f})" in shown
    first = page.plots[0]
    for text in page.texts:
        if text.part == "axis_table" and "/96" in text.line[0].text:
            i = min(
                range(3), key=lambda i: abs(first.at(i, 0)[0] - text.corners.mean(0)[0])
            )
            n = int(text.line[0].text.split("/")[0])
            assert n == round(share("Low dose", AGES[i]) * 0.96)
    assert faults(page) == []
    assert texts(ages()._layout_of(), "axis_table") == []
    beside = ages().axis_table("n", beside=True)
    assert faults(beside._layout_of()) == []


# ---- comparisons


def test_p_values_are_those_of_scipy():
    who = people()
    for test, call in (
        ("chi-square", lambda t: chi2_contingency(t, correction=False)[1]),
        ("fisher", lambda t: fisher_exact(t)[1]),
    ):
        plot = ages().add_comparison("p-value", reference="Placebo", tests=test)
        rows = plot.results.query("statistic == 'p-value'")
        assert len(rows) == 6 and {*rows["versus"]} == {"Placebo"}
        for row in rows.itertuples():
            table = [
                [(who["group"].eq(g) & who["ages"].eq(row.name)).sum(),
                 (who["group"].eq(g) & who["ages"].ne(row.name)).sum()]
                for g in ("Placebo", row.group)
            ]  # fmt: skip
            assert row.value == pytest.approx(call(table), rel=1e-6)
        assert {*plot.results["name"]} == {*AGES}  # no group and no category is lost
        shown = plot.add_bracket("Placebo", "High dose", x=AGES[1])
        (p,) = rows.query(f"group == 'High dose' and name == '{AGES[1]}'")["text"]
        assert f"p = {p}" in texts(shown._layout_of())
        assert any("p-value: " in note for note in shown.notes)
    pairs = (
        ages()
        .add_comparison("p-value", reference="all pairs")
        .results.query("statistic == 'p-value'")
    )
    assert len(pairs) == 9


def test_few_expected_events_are_told_at_the_p_value():
    few = pd.DataFrame({"g": [*"AB"] * 8, "x": ["yes"] * 3 + ["no"] * 13})
    said = "Expected counts below 5, so the chi-square test is only approximate."
    plot = ts.plot.bars(few, "x", one_row_per_subject=True, by="g").add_comparison(
        "p-value", reference="A"
    )
    assert said in plot.notes  # the p-values stand below the axis
    assert said not in plot.axis_table(visible=False).notes
    assert said in plot.add_bracket("A", "B", x="yes").notes
    exact = ts.plot.bars(few, "x", one_row_per_subject=True, by="g").add_comparison(
        "p-value", reference="A", tests="fisher"
    )
    assert said not in exact.add_bracket("A", "B", x="yes").notes


def test_groups_that_share_subjects_are_not_compared():
    plot = ages(total="All").add_comparison("p-value", reference="Placebo")
    assert "No p-value for All: it combines other groups." in plot.notes
    assert len(plot.results.query("statistic == 'p-value'")) == 6


# ---- 100% is not the same for all bars


def doses(**more):
    """Arms with 3, 4, 5 and 6 subjects. Nobody in K has the event Y."""
    table = pd.DataFrame(
        [
            (f"{a}{i}", a, "MF"[i % 2], 1 + i % 3, p)
            for k, a in enumerate("KLMN")
            for i in range(3 + k)
            for p in "XY"
            if (a, p) != ("K", "Y")
        ],
        columns=["id", "arm", "sex", "grade", "event"],
    )
    more = {"id": "id", "panels": "event", "horizontal": False, **more}
    return table, table[["id", "sex"]].drop_duplicates(), more


@pytest.mark.parametrize("stack", [False, "grade"])
def test_no_n_above_a_panel_if_each_bar_has_its_own(stack):
    """100 % is the subjects of the arm, also those without the event."""
    table, _, more = doses(denominator_by="arm", stack=stack)
    who = table[["id", "sex", "arm"]].drop_duplicates()
    plot = ts.plot.bars(table, "arm", subject_data=who, **more)
    assert texts(plot._layout_of(), "panel_labels") == ["X", "Y"]
    found = plot.numbers.groupby(["panel", "name"])["N"].unique()
    size = {"K": 3, "L": 4, "M": 5, "N": 6}
    for (panel, name), subject_data in found.items():
        assert [*subject_data] == [size[name]], panel
    assert not any("order of the legend" in note for note in plot.notes)


def test_no_n_in_the_legend_if_each_bar_has_its_own():
    table, _, more = doses(denominator_by="arm", panels=None, by="sex")
    who = table[["id", "sex", "arm"]].drop_duplicates()
    page = ts.plot.bars(table, "arm", subject_data=who, **more)._layout_of()
    assert texts(page, "legend") == ["F", "M"]


def test_the_n_above_a_panel_is_the_group_also_with_at_risk():
    table, who, more = doses()
    risk = {name: {"sex": "M"} for name in "KLMN"}
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        plot = ts.plot.bars(table, "arm", subject_data=who, at_risk=risk, **more)
    found = texts(plot._layout_of(), "panel_labels")
    assert found == ["X", "N = 18", "Y", "N = 18"]
    assert (plot.numbers["N"] == (who["sex"] == "M").sum()).all()


def test_subjects_with_a_row_are_100_percent_without_out_of():
    table, who, more = doses(denominator="with_record")
    alone = ts.plot.bars(table, "arm", **more).numbers
    pd.testing.assert_frame_equal(
        alone, ts.plot.bars(table, "arm", subject_data=who, **more).numbers
    )
    assert set(alone["N"]) == {18, 15}


def test_out_of_is_still_asked_for_where_100_percent_is_not_known():
    table, _, more = doses()
    with pytest.raises(InputError, match='write denominator="with_record"'):
        ts.plot.bars(table, "arm", **more)
    twice = table.assign(period=table["event"])  # a subject in both groups
    with pytest.raises(InputError, match="subject_data="):
        ts.plot.bars(twice, "arm", by="period", denominator_by="arm", id="id")


def test_no_highest_level_if_every_subject_has_one():
    """A column with one value for each subject and visit has no highest one."""
    rows = pd.DataFrame(
        {
            "id": [1, 1, 2, 2],
            "visit": ["Week 1", "Week 2"] * 2,
            "state": ["seen", "missed", "seen", "seen"],
        }
    )
    said = {"stack": "state", "id": "id", "levels": {"state": ["seen", "missed"]}}
    said |= {"denominator_by": "visit"}
    plot = ts.plot.bars(rows, "visit", **said)
    assert not any(n.startswith("Each subject is counted") for n in plot.notes)
    twice = pd.concat([rows, rows.head(1).assign(state="missed")])
    plot = ts.plot.bars(twice, "visit", **said)
    assert any("at the highest state" in n for n in plot.notes)


# ---- what is wrong is said


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"stack": 3}, "write True, or one variable"),
        ({"stack": True, "at_least": "5%"}, "all parts"),
        ({"stats": "mean"}, "stats"),
        ({"stats": "percent (ci)", "stack": True}, "stats=: .*Leave out stack="),
        ({"stats": "percent (90% ci)", "confidence": 0.95}, "90% and 95% in one"),
        ({"stats": "percent (ci)", "confidence": 0.9}, r'stats="percent \(90% ci\)"'),
        ({"stats": "percent (exact ci)", "percent_ci": "wald"}, "'exact' and 'wald'"),
        ({"stats": "percent (90% byar ci)"}, "is a method for rates"),
        ({"stats": "n (%)"}, "stats= must be one of"),
        ({"horizontal": "yes"}, "write True or False"),
        ({"percent_ci": "exat"}, "percent_ci"),
        ({"confidence": 0.9, "stack": True}, "confidence=: .*Leave out stack="),
        ({"percent_ci": "exact", "stats": "n"}, 'percent_ci=: .*stats="percent"'),
    ],
)
def test_a_wrong_word_is_an_error(more, says):
    with pytest.raises(InputError, match=says):
        ages(**more)


@pytest.mark.parametrize(
    ("figure", "words", "says"),
    [
        ({}, {"reference": "Placebo", "tests": "t test"}, "tests"),
        ({}, {"reference": "Plcebo"}, "there is no group 'Plcebo'.*Placebo"),
        ({"by": None}, {}, "by="),
        ({"stack": True}, {"reference": "Placebo"}, "Leave out stack="),
    ],
)
def test_a_wrong_comparison_is_an_error(figure, words, says):
    with pytest.raises(InputError, match=says):
        ages(**figure).add_comparison("p-value", **words)


def test_a_part_that_this_figure_cannot_have_says_what_to_write():
    calls = [
        (lambda: ages(stack=True).error_bars(), "Leave out stack="),
        (lambda: ages(stats="n").error_bars(), 'stats="percent"'),
        (lambda: ages(horizontal=True).axis_table("n", beside=True), "at the right"),
        (lambda: ages(stack=True).axis_table("n"), "its N stands at its name"),
        (lambda: ages().axis_table("mean"), "'mean' is not known here"),
        (lambda: ages().y_axis(limits=(10, 50)), "start at 0"),
        (lambda: ages().y_axis(scale="log"), "start at 0"),
        (lambda: ages(horizontal=True).x_axis(scale="log"), "start at 0"),
        (lambda: ages().x_axis(limits=(0, 1)), "shows names"),
        (lambda: ages(horizontal=True).add_comparison("p-value", reference=ARMS[0])
         .add_bracket(*ARMS[:2], x=1), "Write y=1, not x="),
        (lambda: ages().add_bracket(*ARMS[:2]), "were not compared"),
        (lambda: ages(horizontal=True).add_points(people(), y="age"),
         "horizontal=False"),
        (lambda: ages().boxes(), "has no boxes"),
        (lambda: ages().group("Nobody", color="red"), "no group 'Nobody'"),
    ]  # fmt: skip
    for call, says in calls:
        with pytest.raises(InputError, match=says):
            call()


def test_parts_that_share_subjects_are_an_error():
    with pytest.raises(InputError, match="would not add up"):
        effects(stack=True, at_least=None)
    with pytest.raises(InputError, match=r"^stack=: the order"):
        ends = data("effects").assign(severity=lambda d: d["severity"].str[:2])
        effects(ends, stack="severity")
    table, who, more = doses(denominator_by="arm", panels=None, stack=True)
    with pytest.raises(InputError, match="arm is what the figure counts"):
        ts.plot.bars(table[table["event"] == "X"], "arm", subject_data=who, **more)
    table["region"] = table["arm"].map({"K": "North", "L": "North"}).fillna("South")
    more["denominator_by"] = "region"
    with pytest.raises(InputError, match="need the same 100%"):
        ts.plot.bars(table[table["event"] == "X"], "arm", subject_data=who, **more)


# ---- any data


def test_polars_and_subject_data():
    study = ts.subject_data(
        pl.from_pandas(people()), id="id", by="group", levels={"group": ARMS}
    )
    plot = study.plot.bars(pl.from_pandas(data("effects")), "term", at_least="8%")
    assert drawn(plot) == drawn(effects())
    assert isinstance(plot.numbers, pl.DataFrame)
    assert isinstance(plot.results, pl.DataFrame)


@pytest.mark.parametrize("more", [{}, {"stack": True}, {"horizontal": True},
                                  {"panels": "sex"}, {"panels": "group"}])  # fmt: skip
@pytest.mark.parametrize("count", [0, 1, 40])
def test_few_subjects(more, count):
    page = ages(people().iloc[:count], **more)._layout_of()
    assert faults(page) == []
    assert ("No values" in texts(page)) == (count == 0)


def test_many_groups_and_long_names():
    table = people()
    table["group"] = [f"A long name of a dose group {i % 12 + 1}" for i in table.index]
    for more in ({}, {"stack": True}, {"horizontal": True}):
        plot = ages(table, levels={"ages": AGES}, **more)
        for one in (plot, plot.legend("right"), plot.font(fontsize=12)):
            assert faults(one._layout_of()) == []
    long = data("effects").assign(
        term=lambda d: "A side effect with a long name, " + d.term
    )
    for more in ({}, {"stack": "severity"}):
        plot = effects(long, at_least="14%", **more).formats(decimal_mark=",")
        assert faults(plot._layout_of()) == []
        assert any("," in t for t in texts(plot._layout_of(), "data_labels"))


def test_names_without_room_turn_and_do_not_meet():
    plot = effects(horizontal=False, panels="sex", at_least="14%")
    page = plot._layout_of()
    assert faults(page) == []
    first = page.plots[0]
    names = [t for t in page.texts if t.part == "tick_labels" and t.axis == "x"
             and t.panel == first.panel.name]  # fmt: skip
    assert {t.rotation for t in names} == {45}
    for i, text in enumerate(names):  # each ends at its bars
        assert abs(text.corners[2][0] - first.at(i, 0)[0]) < 6


@pytest.mark.parametrize("part", range(4))
def test_random_bars_have_whole_texts(part):
    found = [faults_of(random_bars, s) for s in range(1000 * part, 1000 * part + 20)]
    assert [f for _, bad in found for f in bad] == []
    assert sum(whole for whole, _ in found) >= 8
