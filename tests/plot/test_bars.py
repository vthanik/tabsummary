"""Bars: how long each one is, where it starts, and the number that stands at it."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import polars as pl
import pytest
from expected import ARMS, data, from_r
from matplotlib.colors import to_hex
from reading import check_readable, words
from reading import drawn as render

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import styles
from tabsummary.plot._levels import SEVERITY

AGES = ["below 65", "65 to 74", "75 and more"]
BAD = ["MILD", "MODERATE", "SEVERE"]


def people():
    table = data("people")
    cut = pd.cut(table["age"], [0, 64, 74, 120], labels=AGES).astype(object)
    return table.assign(ages=cut)


def ages(table=None, **more):
    more = {"by": "group", "levels": {"group": ARMS, "ages": AGES}, **more}
    return ts.plot.bars(people() if table is None else table, "ages", **more)


def effects(table=None, **more):
    more = {"at_least": "8%", "levels": {"group": ARMS, "severity": BAD}, **more}
    return ts.plot.bars(
        data("effects") if table is None else table, "term", id="id", by="group",
        out_of=people(), **more,
    )  # fmt: skip


def drawn(ax, lying=False):
    """Each bar: place on the axis of the names, start, length, color."""
    out = []
    for p in ax.patches:
        x, y, w, h = p.get_x(), p.get_y(), p.get_width(), p.get_height()
        color = to_hex(p.get_facecolor()).upper()
        out.append((y + h / 2, x, w, color) if lying else (x + w / 2, y, h, color))
    return out


def rows(ax):
    """The height of each name left of a lying figure."""
    return {
        t.xy[1]: t.get_text().replace("\n", " ")
        for t in ax.texts
        if t.xy[0] == 0 and t.xy[1] > 1 and t.get_text() != "0.0"
    }


def near(names, y):
    return names[min(names, key=lambda v: abs(v - y))]


def share(group, age, table=None):
    table = people() if table is None else table
    inside = table[table["group"] == group]
    return 100 * (inside["ages"] == age).sum() / len(inside)


def test_upright_bars_are_the_percents():
    ax = ages().pages[0].axes[0]
    assert [t.get_text() for t in ax.get_xticklabels()] == AGES
    color = {look.fill: name for name, look in styles(ARMS).items()}
    seen = {}
    for x, start, length, fill in drawn(ax):
        seen[AGES[round(x)], color[fill]] = length
        assert start == 0
    assert seen == {(a, g): pytest.approx(share(g, a)) for a in AGES for g in ARMS}


def test_the_number_stands_on_its_bar():
    ax = ages().pages[0].axes[0]
    ends = {(round(x, 6), round(v, 6)) for x, _, v, _ in drawn(ax)}
    texts = [(t.xy, t.get_text()) for t in ax.texts]
    assert len(texts) == 9
    for (x, y), text in texts:
        assert (round(x, 6), round(y, 6)) in ends
        assert text == f"{y:.1f}"


def test_lying_bars_are_the_percents_of_r():
    ax = effects().pages[0].axes[0]
    color = {look.fill: name for name, look in styles(ARMS).items()}
    names, seen = rows(ax), 0
    for y, _, length, fill in drawn(ax, lying=True):
        r = from_r("effects", color[fill], near(names, y), "percent")
        assert length == pytest.approx(r)
        seen += 1
    assert seen > 35
    # From top to bottom the groups stand as in the legend.
    top = sorted(drawn(ax, lying=True), reverse=True)[:3]
    assert [color[t[3]] for t in top] == ARMS


def test_intervals_are_the_ones_of_wilson_in_r():
    ax = effects(stats="percent (ci)").pages[0].axes[0]
    names = rows(ax)
    color = {look.fill: name for name, look in styles(ARMS).items()}
    bars = {round(y, 4): color[f] for y, _, _, f in drawn(ax, lying=True)}
    seen = 0
    for line in ax.lines:
        if line.get_gid() != "interval":
            continue
        (low, high), (y, _) = line.get_data()
        if round(y, 4) not in bars:
            continue  # nobody has it, so there is no bar
        at = bars[round(y, 4)], near(names, y)
        assert low == pytest.approx(from_r("effects", *at, "percent low"), abs=1e-6)
        assert high == pytest.approx(from_r("effects", *at, "percent high"), abs=1e-6)
        seen += 1
    assert seen > 35


def test_parts_of_one_bar_stand_on_each_other_up_to_100():
    plot = ages(stack=True)
    ax = plot.pages[0].axes[0]
    ticks = [t.get_text() for t in ax.get_xticklabels()]
    assert ticks == ["Placebo\n(N = 86)", "Low dose\n(N = 96)", "High dose\n(N = 72)"]
    color = {look.fill: name for name, look in styles(AGES).items()}
    for i, group in enumerate(ARMS):
        bars = sorted(b[1:] for b in drawn(ax) if round(b[0]) == i)
        assert [color[b[2]] for b in bars] == AGES
        lengths = [share(group, a) for a in AGES]
        assert [b[1] for b in bars] == pytest.approx(lengths)
        assert [b[0] for b in bars] == pytest.approx([0, *np.cumsum(lengths)[:-1]])
    assert ax.get_ylim() == (0, 100)


def test_each_subject_counts_at_its_worst():
    plot = effects(stack="severity")
    axes = plot.pages[0].axes
    assert [ax.get_title(loc="left") for ax in axes] == [
        "Placebo (N = 86)", "Low dose (N = 96)", "High dose (N = 72)",
    ]  # fmt: skip
    color = {SEVERITY[name.lower()]: name for name in BAD}
    names, size, seen = (
        rows(axes[0]),
        {"Placebo": 86, "Low dose": 96, "High dose": 72},
        0,
    )
    for ax, group in zip(axes, ARMS, strict=True):
        ends: dict[str, float] = {}
        for y, start, length, fill in drawn(ax, lying=True):
            name = near(names, y)
            n = from_r("effects", group, name, color[fill].lower())
            assert length == pytest.approx(100 * n / size[group])
            assert start == pytest.approx(ends.get(name, 0.0))
            ends[name] = start + length
            seen += 1
        for name, end in ends.items():
            assert end == pytest.approx(from_r("effects", group, name, "percent"))
    assert seen > 50


def test_every_part_has_its_number_or_is_counted():
    plot = effects(stack="severity")
    bars = 0
    inside = 0
    for ax in plot.pages[0].axes:
        places = {}
        for y, start, length, _ in drawn(ax, lying=True):
            places.setdefault(round(y, 4), []).append((start, start + length))
        parts = [p for v in places.values() if len(v) > 1 for p in v]
        bars += len(parts)
        inside += sum(
            any(a < t.xy[0] < b for a, b in places.get(round(t.xy[1], 4), []))
            for t in ax.texts
        )
    assert f"{bars - inside} segments are too small to be labeled." in plot.notes


def test_numbers_of_subjects():
    ax = ages(stats="n", stack=True, lying=True).pages[0].axes[0]
    bars = drawn(ax, lying=True)
    assert sum(b[2] for b in bars) == len(people())
    assert ax.get_xlabel() == "Number of subjects"
    assert {str(int(b[2])) for b in bars} <= {t.get_text() for t in ax.texts}


def test_a_line_shown_in_one_panel_is_counted_in_all():
    table, who = data("effects"), people()
    plot = effects(panels="sex", at_least="12%")
    names = rows(plot.pages[0].axes[0])
    assert len(names) < 20
    color = {look.fill: name for name, look in styles(ARMS).items()}
    for ax, sex in zip(plot.pages[0].axes, "FM", strict=True):
        inside = who[who["sex"] == sex]
        seen = {(near(names, y), color[f]): v for y, _, v, f in drawn(ax, lying=True)}
        for name in names.values():
            for g in ARMS:
                ids = inside.loc[inside["group"] == g, "id"]
                hit = table.loc[(table["term"] == name), "id"]
                percent = 100 * ids.isin(hit).mean()
                assert seen.get((name, g), 0) == pytest.approx(percent)


def test_a_panel_without_any_event_has_zeros():
    who = people()
    women = data("effects").merge(who[["id", "sex"]])
    for some in (women[women["sex"] == "F"], women[women["term"] == "HEADACHE"]):
        plot = effects(some.drop(columns="sex"), panels="sex", at_least=None)
        numbers = plot.numbers
        sizes = who.groupby(["sex", "group"]).size()
        assert set(numbers["panel"]) == {"F", "M"}
        for row in numbers.itertuples():
            assert sizes[row.panel, row.group] == row.N
        assert (numbers["n"] == 0).any()


def test_groups_in_small_figures_say_how_many_they_are_there():
    who = people()
    for lying in (False, True):
        plot = ages(stack=True, panels="sex", lying=lying)
        for ax, sex in zip(plot.pages[0].axes, "FM", strict=True):
            sizes = who[who["sex"] == sex]["group"].value_counts()
            texts = " ".join(t.get_text() for t in [*ax.texts, *ax.get_xticklabels()])
            assert all(f"N = {sizes[g]}" in texts for g in ARMS)
        check_readable(plot)


def test_missing_values_are_a_white_part():
    table = people()
    table.loc[table.index % 5 == 0, "ages"] = None
    ax = ages(table, stack=True).pages[0].axes[0]
    white = [b for b in drawn(ax) if b[3] == "#FFFFFF"]
    assert len(white) == 3
    assert all(b[1] + b[2] == pytest.approx(100) for b in white)


def test_subjects_without_a_row_are_told():
    table = people()
    some = table[table.index % 4 > 0]
    plot = ages(some, stack=True, id="id", out_of=table)
    gone = len(table) - len(some)
    assert f"Remainder of the bar = {gone} subjects with missing ages." in plot.notes
    ends = [b[1] + b[2] for b in drawn(plot.pages[0].axes[0])]
    assert max(ends) < 100


def test_a_long_table_takes_several_pages():
    plot = effects(at_least=None)
    terms = data("effects")["term"].nunique()
    seen = [name for page in plot.pages for name in rows(page.axes[0]).values()]
    assert len(seen) == len(set(seen)) == terms
    assert len(plot.pages) > 5
    assert max(p.get_figheight() for p in plot.pages) < 10


def test_bars_beyond_the_axis_are_told():
    plot = ages(y_axis={"max": 50})
    assert "3 bars extend beyond the axis range." in plot.notes


def test_polars_and_subject_data():
    study = ts.subject_data(
        pl.from_pandas(people()), id="id", by="group", levels={"group": ARMS}
    )
    plot = study.plot.bars(pl.from_pandas(data("effects")), "term", at_least="8%")
    here = drawn(plot.pages[0].axes[0], lying=True)
    assert here == drawn(effects().pages[0].axes[0], lying=True)


@pytest.mark.parametrize("more", [{}, {"stack": True}, {"stats": "percent (ci)"},
                                  {"lying": True}])  # fmt: skip
@pytest.mark.parametrize("count", [0, 1, 40])
def test_readable_with_few(more, count):
    plot = ages(people().iloc[:count], **more)
    check_readable(plot)
    assert ("No values" in words(plot.pages[0])) == (count == 0)


def test_readable_with_eight_groups_and_long_names():
    table = people()
    table["group"] = [f"A long name of a dose group {i % 8 + 1}" for i in table.index]
    for more in ({}, {"stack": True}, {"lying": True}, {"legend": "right"}):
        check_readable(ages(table, levels={"ages": AGES}, **more))
    long = data("effects").assign(
        term=lambda d: "A side effect with a long name, " + d.term
    )
    for more in ({}, {"stack": "severity"}, {"decimal_mark": ","}):
        check_readable(effects(long, at_least="14%", **more))


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"stack": 3}, "write True, or one column"),
        ({"stack": True, "stats": "percent (ci)"}, "side by side"),
        ({"stack": True, "at_least": "5%"}, "all parts"),
        ({"stats": "mean"}, "stats"),
        ({"y_axis": "log"}, "start at 0"),
        ({"y_axis": {"min": 10}}, "start at 0"),
        ({"x_axis": {"max": 10}}, "shows names"),
        ({"x_lines": 3}, "Write y_lines="),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises(InputError, match=says):
        ages(**more)


def test_parts_that_share_subjects_are_an_error():
    with pytest.raises(InputError, match="would not add up"):
        effects(stack=True, at_least=None)
    with pytest.raises(InputError, match="each group is a small figure"):
        effects(stack="severity", panels="sex")
    with pytest.raises(InputError, match=r"^stack=: the order"):
        ends = data("effects").assign(severity=lambda d: d["severity"].str[:2])
        effects(ends, stack="severity", levels={"group": ARMS})


def test_the_legend_shows_the_number_that_is_100_percent():
    plot = effects(percent_of="any event")
    whole = plot.numbers.groupby("group")["N"].max()
    assert whole["Placebo"] < 86
    seen = words(plot.figure)
    assert all(f"{g} (N = {whole[g]})" in seen for g in ARMS)


def test_each_small_figure_says_how_many_people_it_has():
    who = people()
    sizes = who.groupby(["sex", "group"]).size()
    for plot in (ages(panels="sex"), effects(panels="sex")):
        titles = [ax.get_title("left") for ax in plot.pages[0].axes]
        assert titles == [
            f"{sex}\nN = {', '.join(str(sizes[sex, g]) for g in ARMS)}" for sex in "FM"
        ]
        assert (
            "N = number of subjects in each group, in the order of the "
            "legend." in plot.notes
        )
        assert "Placebo" in words(plot.figure)
        check_readable(plot)
    some = who.query("group == 'Placebo'")
    plot = ts.plot.bars(
        data("effects").merge(some[["id"]]), "term", stack="severity", id="id",
        panels="sex", out_of=some, levels={"severity": BAD},
    )  # fmt: skip
    titles = [ax.get_title("left") for ax in plot.pages[0].axes]
    assert titles == ["F\nN = 53", "M\nN = 33"]


def test_notes_have_the_words_of_the_figure():
    plot = effects(stack="severity", labels={"severity": "Severity"})
    assert "Each subject is counted at the highest severity." in plot.notes
    assert "Bars with at least 8% in any group are shown." in plot.notes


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
    more = {"id": "id", "panels": "event", "lying": False, **more}
    return table, table[["id", "sex"]].drop_duplicates(), more


def titles(plot):
    return [ax.get_title(loc="left") for ax in plot.pages[0].axes]


@pytest.mark.parametrize("stack", [False, "grade"])
def test_no_n_above_a_panel_if_each_bar_has_its_own(stack):
    table, people, more = doses(percent_of="arm", stack=stack)
    plot = ts.plot.bars(table, "arm", out_of=people, **more)
    assert titles(plot) == ["X", "Y"]
    found = plot.numbers.groupby(["panel", "name"])["N"].unique()
    size = {"K": 3, "L": 4, "M": 5, "N": 6}
    for (panel, name), out_of in found.items():
        nobody = (panel, name) == ("Y", "K")
        assert [*out_of] == [0 if nobody else size[name]]
    assert not any("order of the legend" in note for note in plot.notes)


def test_no_n_in_the_legend_if_each_bar_has_its_own():
    table, people, more = doses(percent_of="arm", panels=None, by="sex")
    plot = ts.plot.bars(table, "arm", out_of=people, **more)
    entries = [e.label for s in plot.pages[0].sections for e in s.entries]
    assert entries == ["F", "M"]


def test_the_n_above_a_panel_is_the_group_also_with_at_risk():
    table, people, more = doses()
    risk = {name: {"sex": "M"} for name in "KLMN"}
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        plot = ts.plot.bars(table, "arm", out_of=people, at_risk=risk, **more)
    assert titles(plot) == ["X\nN = 18", "Y\nN = 18"]
    men = (people["sex"] == "M").sum()
    assert (plot.numbers["N"] == men).all()  # also of the bar that nobody has


@pytest.mark.parametrize("base", ["arm", "any event"])
def test_subjects_with_a_row_are_100_percent_without_out_of(base):
    table, people, more = doses(percent_of=base)
    alone = ts.plot.bars(table, "arm", **more).numbers
    pd.testing.assert_frame_equal(
        alone, ts.plot.bars(table, "arm", out_of=people, **more).numbers
    )
    if base == "any event":
        assert set(alone["N"]) == {18, 15}  # in Y nobody is from K


def test_out_of_is_still_asked_for_where_100_percent_is_not_known():
    table, _, more = doses()
    with pytest.raises(InputError, match='write percent_of="any event"'):
        ts.plot.bars(table, "arm", **more)
    twice = table.assign(period=table["event"])  # a subject in both groups
    with pytest.raises(InputError, match="out_of="):
        ts.plot.bars(twice, "arm", by="period", percent_of="arm", id="id")


def test_parts_of_one_bar_need_the_same_100_percent():
    table, people, more = doses(percent_of="arm", panels=None, stack=True)
    one = table[table["event"] == "X"]
    with pytest.raises(InputError, match="need the same 100%"):
        ts.plot.bars(one, "arm", out_of=people, **more)


# ---- names that have no room below the bars


def many_arms(name="Arm {:02d}", count=13, **more):
    table = pd.DataFrame(
        [
            (f"{a}-{i}", name.format(a), ("Mild", "Severe")[i % 2], p)
            for a in range(1, count + 1)
            for i in range(6)
            for p in ("Local", "Other", "Systemic")
        ],
        columns=["id", "arm", "grade", "kind"],
    )
    more = {"stack": "grade", "panels": "kind", "lying": False, **more}
    return ts.plot.bars(table, "arm", id="id", percent_of="arm", **more)


@pytest.mark.parametrize("name", ["Arm {:02d}", "Vaccine_{:02d}", "Vaccine with B {}"])
def test_names_without_room_stand_upright(name):
    plot = many_arms(name)
    check_readable(plot)
    canvas = render(plot.pages[0])
    for ax in plot.pages[0].axes:
        boxes = [t.get_window_extent(canvas) for t in ax.get_xticklabels()]
        assert len(boxes) == 13
        assert all(a.x1 < b.x0 for a, b in itertools.pairwise(boxes))
        # Each name ends at its bar, so it is clear to which one it belongs.
        for box, bar in zip(boxes, ax.get_xticks(), strict=True):
            middle = ax.transData.transform((bar, 0))[0]
            assert abs((box.x0 + box.x1) / 2 - middle) < 2


def test_names_with_room_stay_flat():
    plot = many_arms(count=4, panels=None)
    assert {t.get_rotation() for t in plot.axes.get_xticklabels()} == {0}


def test_too_many_names_below_the_bars_are_an_error():
    with pytest.raises(InputError, match=r"26 names have no room.*lying=True"):
        many_arms(count=26)
    check_readable(many_arms(count=26, lying=None))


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
    said |= {"percent_of": "visit"}
    plot = ts.plot.bars(rows, "visit", **said)
    assert not any(n.startswith("Each subject is counted") for n in plot.notes)
    twice = pd.concat([rows, rows.head(1).assign(state="missed")])
    plot = ts.plot.bars(twice, "visit", **said)
    assert any("at the highest state" in n for n in plot.notes)


def test_a_level_needs_an_interval():
    with pytest.raises(InputError, match=r'confidence= needs stats="percent \(ci\)"'):
        ages(confidence=0.9)
    assert "90% CI" in " ".join(ages(stats="percent (ci)", confidence=0.9).notes)


def test_a_color_with_a_name_has_shades_too():
    said = {"stack": "severity", "beside": True}
    named = effects(**said, colors={"Placebo": "red"})
    coded = effects(**said, colors={"Placebo": "#ff0000"})
    one, two, own = (
        {c for *_, c in drawn(p.axes)} for p in (named, coded, effects(**said))
    )
    assert one == two != own
