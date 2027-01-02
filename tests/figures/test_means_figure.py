"""Means of each group at each place: against R, and what the figure promises."""

from __future__ import annotations

from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ROOT = Path(__file__).parents[2] / "validation"
ARMS = ["Placebo", "Low dose", "High dose"]
WEEKS = [0, 2, 4, 6, 8, 12, 16, 20, 24, 26]


def data(name):
    return pd.read_csv(ROOT / "data" / f"plot_{name}.csv")


@cache
def r_numbers():
    table = pd.read_csv(ROOT / "expected" / "plots.csv", keep_default_na=False)
    keys = zip(table["figure"], table["group"], table["at"], table["stat"], strict=True)
    return dict(zip(keys, pd.to_numeric(table["value"]), strict=True))


def alt():
    labs = data("labs")
    return labs[labs["test"].str.startswith("Alanine")]


SAID = {"x": "week", "id": "id", "by": "group", "levels": {"group": ARMS}}


def draw(table=None, value="value", **more):
    return ts.plot.means(alt() if table is None else table, value, **{**SAID, **more})


def marks(plot, part, panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def found(plot, panel=0):
    """By group and place, from what is drawn: middle, low, high."""
    out = {}
    for m in marks(plot, "points", panel):
        for x, y in zip(m.x, m.y, strict=True):
            out[m.group, float(x)] = [float(y), np.nan, np.nan]
    for m in marks(plot, "intervals", panel):
        for x, a, b in zip(m.x, m.y, m.y2, strict=True):
            out[m.group, float(x)][1:] = [float(a), float(b)]
    return out


def places(plot, part="points", panel=0):
    """On the page: where each thing stands, in points, by group."""
    p = plot._layout_of().plots[panel]
    return {
        m.group: [float(v) + m.aside for v in p.left + p.x.scale(m.x) * p.wide]
        for m in p.marks if m.part == part
    }  # fmt: skip


def shown(plot, part=""):
    return [t.replace("\n", " ") for t in texts(plot._layout_of(), part)]


def ticks(plot, panel=0):
    side = plot._layout_of().plots[panel].x
    return dict(zip(side.texts, side.places, strict=True))


def notes(plot):
    return " ".join(plot.notes)


# ---- the numbers


@pytest.mark.parametrize(
    ("stats", "want"),
    [
        ("mean (ci)", ("mean", "low", "high")),
        ("median (q1, q3)", ("median", "q1", "q3")),
        ("median (min, max)", ("median", "min", "max")),
        ("geometric mean (ci)", ("gmean", "glow", "ghigh")),
    ],
)
def test_symbols_and_intervals_are_the_numbers_of_r(stats, want):
    here = found(draw(stats=stats))
    assert {*here} == {(g, w) for g in ARMS for w in WEEKS}
    for (group, week), three in here.items():
        r = [r_numbers()["visits", group, f"{week:g}", s] for s in want]
        assert three == pytest.approx(r, rel=1e-9)


@pytest.mark.parametrize("spread", ["sd", "se"])
def test_sd_and_se_go_down_and_up(spread):
    for (group, week), three in found(draw(stats=f"mean ({spread})")).items():
        mean, by = (r_numbers()["visits", group, f"{week:g}", s]
                    for s in ("mean", spread))  # fmt: skip
        assert three == pytest.approx((mean, mean - by, mean + by), rel=1e-9)


def test_relative_to_a_group_is_the_welch_interval():
    plot = draw(value="change", relative_to="Placebo")
    here = found(plot)
    assert {g for g, _ in here} == {"Low dose", "High dose"}
    assert len(here) == 18
    for (group, week), three in here.items():
        r = [r_numbers()["change to placebo", group, f"{week:g}", s]
             for s in ("difference", "low", "high")]  # fmt: skip
        assert three == pytest.approx(r, rel=1e-8)
    label = " ".join(shown(plot, "axis_labels"))
    assert "mean difference to Placebo (95% CI)" in label
    # The reference is no line of the figure, but its subjects are still counted.
    assert "Placebo" in shown(plot, "axis_table")
    assert plot._layout_of().plots[0].y.scale.low < 0
    result = plot.results
    p = result[(result["statistic"] == "p-value") & (result["x"] == 8)]
    assert set(p["versus"]) == {"Placebo"} and set(p["method"]) == {"Welch t test"}
    week = alt()[lambda d: d.week == 8]
    table = ts.table(week, id="id", columns="group").add_summary("change", stats="mean")
    said = str(table.add_comparison("p-value", to="Placebo"))
    for text in p["text"]:
        assert text in said


def test_a_geometric_mean_gives_a_ratio_with_a_line_at_one():
    plot = draw(stats="geometric mean (ci)", relative_to="Placebo")
    assert "geometric mean ratio to Placebo" in " ".join(shown(plot, "axis_labels"))
    p = plot._layout_of().plots[0]
    (line,) = [s for s in plot._layout_of().strokes if s.part == "reflines"]
    assert line.y == pytest.approx(p.bottom + p.high * float(p.y.scale(1)))
    assert min(plot.numbers["low"]) > 0.5 and max(plot.numbers["high"]) < 2.5


def test_compare_words_and_unknown_groups_are_errors():
    with pytest.raises(InputError, match=r"relative_to=.*Placebo"):
        draw(relative_to="Placbo")
    with pytest.raises(InputError, match=r"relative_to=.*by="):
        draw(by=None, levels=None, relative_to="Placebo")
    first = draw(value="change", relative_to=ARMS[0])
    assert found(first) == found(draw(value="change", relative_to="Placebo"))


def test_the_groups_may_come_from_the_subjects():
    people = alt().drop_duplicates("id")[["id", "group"]]
    study = ts.subject_data(people, id="id", by="group", levels={"group": ARMS})
    values = alt().drop(columns="group")
    plot = study.plot.means(values, "change", x="week", relative_to="Placebo")
    assert found(plot) == found(draw(value="change", relative_to="Placebo"))


def test_added_values_of_the_subjects_stand_beside_the_interval():
    plot = draw().add_points(y="value", alpha=0.3)
    for size in ((7, 4.5), (3.5, 4)):
        some = plot.layout(width=size[0], height=size[1]).y_axis(label="U/L")
        own = {m.group: m.aside for m in marks(some, "points") if m.key}
        bar = {m.group: m.aside for m in marks(some, "intervals")}
        one = [v for g in ARMS for v in (own[g], bar[g])]
        assert one == sorted(one) and len(set(one)) == 6
    bare = plot.intervals(visible=False)
    assert {m.aside for m in marks(bare, "points")} == {0}


def test_a_group_with_subjects_of_the_reference_is_noted():
    plot = draw(relative_to=ARMS[0], total="Everybody")
    said = f"Not compared with {ARMS[0]}, because of common subjects: Everybody."
    assert said in plot.notes
    assert "Everybody" not in set(plot.numbers["group"])
    assert "common subjects" not in notes(draw(relative_to=ARMS[0]))


def test_numbers_and_results_have_every_place():
    plot = draw()
    rows = plot.numbers
    assert list(rows.columns) == [
        "panel", "group", "x", "n", "statistic", "value", "low", "high",
    ]  # fmt: skip
    assert len(rows) == 30 and set(rows["statistic"]) == {"mean"}
    mine = plot.results.set_index(["group", "x", "statistic"])["value"]
    for row in rows.itertuples():
        assert mine[row.group, row.x, "mean"] == row.value
        assert mine[row.group, row.x, "mean ci low"] == row.low
        assert mine[row.group, row.x, "n"] == row.n
    # A look never changes them.
    other = plot.intervals(visible=False).x_axis(limits=(0, 8)).lines(visible=False)
    assert other.numbers.equals(rows) and other.results.equals(plot.results)


def test_polars_gives_the_same_figure():
    plot = draw(pl.from_pandas(alt()))
    assert found(plot) == found(draw())
    assert isinstance(plot.numbers, pl.DataFrame)


def test_the_number_of_subjects_stands_below_each_visit():
    page = draw()._layout_of()
    cells = [t for t in page.texts if t.part == "axis_table"]
    p = page.plots[0]
    seen = 0
    for name in ARMS:
        (row,) = (t.y for t in cells if t.line[0].text == name)
        for t in cells:
            text = t.line[0].text
            if abs(t.y - row) < 1 and text.isdigit():
                middle = (t.corners[:, 0].min() + t.corners[:, 0].max()) / 2
                week = min(
                    WEEKS, key=lambda w: abs(p.left + p.x.scale(w) * p.wide - middle)
                )
                assert int(text) == r_numbers()["visits", name, str(week), "n"]
                seen += 1
    assert seen == 30


# ---- one mean for each group, and any column on the x axis

PEOPLE = pd.DataFrame(
    [
        {"id": i, "sex": s, "smoker": k, "age": a, "region": r,
         "bmi": 20 + i % 7 + 2 * (k == "yes")}
        for i, (s, k, a, r) in enumerate(
            (s, k, a, r) for s in "FM" for k in ("no", "yes")
            for a in ("18-39", "40-64", "65+") for r in ("North", "South")
            for _ in range(4)
        )
    ]
)  # fmt: skip


def test_a_mean_for_each_group_without_visits():
    plot = ts.plot.means(PEOPLE, "bmi", by="smoker")
    assert [*ticks(plot)] == ["no", "yes"]
    assert not marks(plot, "lines")
    assert not shown(plot, "legend")
    assert shown(plot, "axis_table") == ["n", "48", "48"]
    want = PEOPLE.groupby("smoker")["bmi"].mean()
    assert list(plot.numbers["value"]) == pytest.approx([*want])


def test_places_without_an_order_are_not_joined():
    """A line from North to South would say that something lies between them."""
    more = {"y": "bmi", "by": "smoker"}
    plot = ts.plot.means(PEOPLE, **more, x="region")
    assert not marks(plot, "lines") and len(marks(plot, "points")) == 2
    assert marks(plot.lines(), "lines")  # the user knows it better
    ordered = {"region": ["South", "North"]}
    assert marks(ts.plot.means(PEOPLE, **more, x="region", levels=ordered), "lines")
    kind = pd.Categorical(PEOPLE["region"], ["South", "North"], ordered=True)
    table = PEOPLE.assign(region=kind)
    assert marks(ts.plot.means(table, **more, x="region"), "lines")
    loose = PEOPLE.assign(region=PEOPLE["region"].astype("category"))
    assert not marks(ts.plot.means(loose, **more, x="region"), "lines")
    coded = PEOPLE.assign(regionN=PEOPLE["region"].map({"North": 2, "South": 1}))
    plot = ts.plot.means(coded, **more, x="region")
    assert marks(plot, "lines") and [*ticks(plot)] == ["South", "North"]


def test_each_row_counts_once_without_id():
    said = "Each row of the data counts as one value of its own."
    assert said in ts.plot.means(PEOPLE, "bmi", x="age").notes
    assert said not in ts.plot.means(PEOPLE, "bmi", x="age", id="id").notes
    twice = pd.concat([alt(), alt().iloc[:1]])
    with pytest.raises(InputError, match="has 2 values of value at week 0"):
        draw(twice)
    assert draw(twice, id=None).numbers["n"].sum() == len(alt()["value"].dropna()) + 1


def test_from_subject_data_with_all_subjects():
    people = ts.subject_data(data("people"), id="id", by="group", levels=SAID["levels"])
    table = alt()[lambda d: d["id"] != data("people")["id"][0]].drop(columns="group")
    plot = people.plot.means(table, "value", x="week")
    assert any("1 with no row" in n for n in plot.notes)
    gone = alt().copy()
    gone.loc[gone["id"] == gone["id"].iloc[0], "value"] = np.nan
    assert "1 of 254" in draw(gone).notes[0]


# ---- where the visits stand

NAMED = pd.DataFrame(
    [{"id": i, "v": f"Week {w}", "value": w + i} for i in range(3) for w in (1, 2, 12)]
)


def test_named_visits_stand_at_their_week():
    plot = ts.plot.means(NAMED, "value", x="v", id="id")
    assert ticks(plot) == {"Week 1": 1, "Week 2": 2, "Week 12": 12}
    assert not faults(plot._layout_of())
    assert set(plot.numbers["x"]) == {"Week 1", "Week 2", "Week 12"}
    # The time stands in the names of the data, if the new names do not have it.
    names = {"First": "Week 1", "Second": "Week 2", "Last": "Week 12"}
    plot = ts.plot.means(NAMED, "value", x="v", id="id", levels={"v": names})
    assert ticks(plot) == {"First": 1, "Second": 2, "Last": 12}
    joined = {"Early": ["Week 1"], "Late": ["Week 12"]}
    plot = ts.plot.means(NAMED, "value", x="v", id="id", levels={"v": joined})
    assert ticks(plot) == {"Early": 1, "Late": 12}


def test_a_visit_or_a_time_is_a_place_on_the_axis():
    plot = ts.plot.means(NAMED, "value", x="v", id="id")

    def line(plot):
        page = plot._layout_of()
        (one,) = [s for s in page.strokes if s.part == "reflines"]
        p = page.plots[0]
        return (one.x - p.left) / p.wide, p.x.scale

    at, scale = line(plot.add_refline(x="Week 2"))
    assert at == pytest.approx(float(scale(2)))
    at, scale = line(plot.add_refline(x=7))
    assert at == pytest.approx(float(scale(7)))
    with pytest.raises(InputError, match=r"'Week 3' is no place.*'Week 1', 'Week 2'"):
        plot.add_refline(x="Week 3")
    limited = plot.x_axis(limits=("Week 1", "Week 2"))
    assert [*ticks(limited)] == ["Week 1", "Week 2"]


def test_equal_distances():
    plot = ts.plot.means(NAMED, "value", x="v", id="id").x_axis(scale="equal")
    (at,) = places(plot).values()
    assert at[1] - at[0] == pytest.approx(at[2] - at[1])
    # 7 is still week 7: half way between week 2 and week 12.
    page = plot.add_refline(x=7)._layout_of()
    (line,) = [s for s in page.strokes if s.part == "reflines"]
    assert line.x == pytest.approx((at[1] + at[2]) / 2)
    with pytest.raises(InputError, match=r"scale= is 'linear', 'log' or 'equal'"):
        plot.x_axis(scale="steps")
    with pytest.raises(InputError, match=r"equal.*places"):
        ts.plot.scatter(NAMED, x="id", y="value", id="id").x_axis(scale="equal")


def test_visits_too_close_to_each_other_stand_at_equal_distances():
    weeks = [1, 2, 4, 8, 12, 24, 52, 104]
    table = pd.DataFrame(
        [{"id": i, "v": f"Week {w}", "value": w % 7 + i}
         for i in range(5) for w in weeks]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="v", id="id", labels={"v": "Visit"})
    (at,) = places(plot).values()
    assert np.diff(at) == pytest.approx([np.diff(at)[0]] * 7)
    note = "The axis of visit is not drawn to scale."
    assert note in plot.notes
    assert not faults(plot._layout_of())
    # The user decides.
    true = plot.x_axis(scale="linear", ticks={"1": 1, "52": 52, "104": 104})
    assert note not in true.notes
    (at,) = places(true).values()
    assert at[1] - at[0] < 10


def test_numbers_that_are_close_have_marks_where_there_is_room():
    hours = [0, 0.5, 1, 2, 4, 8, 12, 24]
    table = pd.DataFrame(
        [{"id": i, "hour": h, "value": 50 * np.exp(-h / 6) + i}
         for i in range(5) for h in hours]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="hour", id="id")
    at = [*ticks(plot).values()]
    assert at[0] == 0 and at[-1] == 24 and {*at} < {*hours}
    assert "Number of subjects not shown at 0.5 and 1." in notes(plot)
    assert not faults(plot._layout_of())
    # Every point is drawn, at its true time.
    assert set(plot.numbers["x"]) == {*hours}
    assert "not shown at" not in notes(plot.axis_table(visible=False))
    assert "not shown at 0, 0.5, 1, 2, 4, 8 and 12" in notes(plot.x_axis(ticks=[24]))


def test_marks_at_calculated_times_are_rounded():
    table = pd.DataFrame(
        [{"id": i, "log": float(np.log(h + 1)), "value": h + i}
         for i in range(3) for h in (1, 5, 10, 18)]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="log", id="id")
    assert [*ticks(plot)] == ["0.69", "1.79", "2.40", "2.94"]


def test_dates_stand_on_a_calendar():
    days = pd.to_datetime(["2024-01-10", "2024-03-01", "2024-07-15"])
    table = pd.DataFrame(
        [{"id": i, "day": d, "value": i + d.month} for i in range(4) for d in days]
    )
    plot = ts.plot.means(table, "value", x="day", id="id")
    (at,) = places(plot).values()
    assert (at[2] - at[1]) / (at[1] - at[0]) == pytest.approx(136 / 51)
    assert not faults(plot._layout_of())
    assert plot.numbers["x"].tolist() == [*days]


def test_a_visit_apart():
    table = alt().replace({"visit": {"Week 26": "End"}})
    order = ["Baseline", "Week 2", "Week 8", "End"]
    levels = SAID["levels"] | {"visit": order}
    plot = draw(table, x="visit", levels=levels, apart="End")
    at = ticks(plot)
    assert [at[k] for k in order[:3]] == [0, 2, 8] and at["End"] > 8
    # No line leads to it, and a line stands before it.
    assert all(len(m.x) == 3 for m in marks(plot, "lines"))
    assert all(len(m.x) == 4 for m in marks(plot, "points"))
    page = plot._layout_of()
    (line,) = [s for s in page.strokes if s.part == "reflines" and s.x == s.x2]
    p = page.plots[0]
    a, b = (p.left + float(p.x.scale(at[k])) * p.wide for k in ("Week 8", "End"))
    assert a + 5 < line.x < b - 5
    renamed = draw(table, x="visit", levels=levels, apart={"Last value": "End"})
    assert [*ticks(renamed)] == [*order[:3], "Last value"]
    with pytest.raises(InputError, match="no visit"):
        draw(table, x="visit", levels=levels, apart="99")
    # Also beside visits without a time.
    names = {"Baseline": "First", "Week 2": "Second", "Week 8": "Third"}
    plot = draw(table.replace({"visit": names}), x="visit", apart="End",
                levels={"visit": [*names.values(), "End"]})  # fmt: skip
    at = ticks(plot)
    assert at["End"] - at["Third"] > at["Third"] - at["Second"]


@pytest.mark.parametrize("more", [{}, {"apart": "Week 12"}])
def test_a_visit_with_name_and_value_exchanged_is_named(more):
    turned = {"Week 1": "1", "Week 12": "Week 12"}
    said = r"'Week 1' holds '1', which is not in v\..*\{'v': \{'1': 'Week 1'\}\}"
    with pytest.raises(InputError, match=said):
        ts.plot.means(NAMED, "value", x="v", id="id", levels={"v": turned}, **more)
    known = {"One": "Week 1", "Later": "Week 52"}
    plot = ts.plot.means(NAMED, "value", x="v", id="id", levels={"v": known})
    assert set(plot.numbers["x"]) == {"One"}


# ---- a visit without a value

GAP = pd.DataFrame(
    [
        {"id": f"{g}{i}", "arm": g, "visit": f"Week {w}", "day": 7 * w, "value": w + i}
        for g in "AB" for i in range(4) for w in (0, 4, 8, 12)
        if not (g == "A" and w == 8)
    ]
)  # fmt: skip


def test_no_line_leads_over_a_missed_visit():
    more = {"id": "id", "by": "arm"}
    plot = ts.plot.means(GAP, "value", x="visit", **more)
    lines = {m.group: m for m in marks(plot, "lines")}
    assert np.isnan(lines["A"].y).sum() == 1 and not np.isnan(lines["B"].y).any()
    said = "The line is interrupted where a value is missing: A at Week 8."
    assert said in plot.notes
    joined = plot.lines(missing="join")
    assert not any(np.isnan(m.y).any() for m in marks(joined, "lines"))
    assert "interrupted" not in notes(joined)
    assert "interrupted" not in notes(plot.lines(visible=False))
    # Days are no visits: nobody must have been there on day 56.
    plot = ts.plot.means(GAP, "value", x="day", **more)
    assert "interrupted" not in notes(plot)
    assert all(np.isfinite(m.y).all() for m in marks(plot, "lines"))
    # But an empty value in a row of the data was a missed measurement.
    day = GAP["day"].eq(28) & GAP["arm"].eq("B")
    empty = GAP.assign(value=GAP["value"].where(~day).astype(float))
    plot = ts.plot.means(empty, "value", x="day", **more)
    assert "B at 28." in notes(plot)
    with pytest.raises(InputError, match="missing= is 'gap' or 'join'"):
        plot.lines(missing="drop")


# ---- how it looks


def test_groups_stand_beside_each_other_only_for_their_intervals():
    plot = draw()
    at = places(plot)
    gaps = np.diff([at[g] for g in ARMS], axis=0)
    assert gaps.min() > 4
    assert gaps.max() < 9
    for part in ("intervals", "lines"):
        for g, there in places(plot, part).items():
            assert there == pytest.approx(at[g])
    for other in (plot.intervals(visible=False), draw(stats="mean")):
        at = places(other)
        assert at[ARMS[0]] == at[ARMS[1]] == at[ARMS[2]]
    # Also on a log axis.
    table = pd.DataFrame(
        [{"id": f"{g}{i}{d}", "arm": g, "dose": d, "value": d + i}
         for g in "AB" for i in range(4) for d in (1, 10, 100)]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="dose", by="arm").x_axis(scale="log")
    at = places(plot)
    assert np.subtract(at["B"], at["A"]) == pytest.approx([7, 7, 7])


def beyond_the_ends(plot):
    """By panel: the least free space between the symbols or bars and the ends."""
    out = []
    for p in plot._layout_of().plots:
        near = []
        for m in p.marks:
            if m.part in ("points", "intervals"):
                half = m.caps / 2 if m.part == "intervals" else 4.5 / 2
                at = p.x.scale(m.x) * p.wide + m.aside
                near += [at.min() - half, p.wide - at.max() - half]
        out.append(min(near))
    return out


@pytest.mark.parametrize("more", [{}, {"levels": {"week": [0, 12, 24]}}])
def test_symbols_in_narrow_panels_do_not_touch_the_ends_of_the_axis(more):
    some = alt()[alt()["week"].isin([0, 12, 24])]
    table = pd.concat([some.assign(test=f"Test {k}") for k in "ABCD"])
    plot = draw(table, panels="test", **more).layout(columns=4, width=6.5)
    assert min(beyond_the_ends(plot)) > 0.5
    wide = draw(some)
    assert min(beyond_the_ends(wide)) > 0.5


def test_the_ends_that_the_user_writes_stay():
    some = alt()[alt()["week"].isin([0, 12, 24])]
    table = pd.concat([some.assign(test=f"Test {k}") for k in "ABCD"])
    plot = draw(table, panels="test").layout(columns=4, width=6.5)
    scale = plot.x_axis(limits=(0, 24))._layout_of().plots[0].x.scale
    assert (scale.low, scale.high) == (0, 24)


def test_a_group_never_stands_at_the_time_of_another_day():
    hours = [1, 5, 10, 18, 36]
    table = pd.DataFrame(
        [
            {"id": f"{g}{i}", "arm": g, "hour": h, "value": 40 - h + i}
            for g in "ABCDEF" for i in range(4) for h in hours
        ]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="hour", id="id", by="arm")
    p = plot._layout_of().plots[0]
    hour = p.wide / (p.x.scale.high - p.x.scale.low)
    away = max(abs(m.aside) for m in p.marks) / hour
    assert 0 < away <= 0.15 * 4 + 1e-9  # 4 hours is the smallest distance


def test_one_word_changes_one_part():
    plot = draw().group("Placebo", color="gray", linewidth=3)
    looks = plot._looks()
    for m in marks(plot, "lines") + marks(plot, "points"):
        gray = looks.look(m.part, m.group, own=m.own)["color"] == "gray"
        assert gray == (m.group == "Placebo")
    assert not marks(plot.points(visible=False), "points")
    assert "percent" not in " ".join(shown(plot))
    share = alt().assign(value=lambda d: d["value"] / 200)
    plot = draw(share).y_axis(format="percent")
    assert any(t.endswith("%") for t in shown(plot, "tick_labels"))


def test_the_legend_shows_line_and_symbol():
    page = draw().legend("bottom")._layout_of()
    assert [k.entry.label for k in page.keys] == ARMS
    assert {(k.entry.part, k.entry.sign) for k in page.keys} == {("lines", "points")}
    page = draw().legend("bottom").lines(visible=False)._layout_of()
    assert {(k.entry.part, k.entry.sign) for k in page.keys} == {("points", "")}
    looks = {(k.entry.own["linestyle"], k.entry.own["marker"]) for k in page.keys}
    assert len(looks) == 3


def test_only_the_upper_half_of_the_intervals():
    plot = draw(stats="mean (sd)", intervals="upper")
    for middle, low, _ in found(plot).values():
        assert low == middle
    (first, *_) = marks(plot, "intervals")
    assert first.caps_at == "end"
    assert "Error bars = mean + SD." in plot.notes
    assert plot.numbers["low"].equals(draw(stats="mean (sd)").numbers["low"])
    with pytest.raises(InputError, match="intervals="):
        draw(intervals="up")


def test_an_interval_beyond_the_limits_goes_on_with_an_arrow():
    plot = draw(stats="mean (sd)").y_axis(limits=(None, 25))
    assert max(v[2] for v in found(plot).values()) == 25
    assert "Arrow = the interval goes on beyond the axis." in plot.notes


def test_notes_say_what_the_intervals_are():
    assert "Error bars = 95% CI for the mean" in notes(draw())
    assert "Error bars = 90% CI for the mean" in notes(draw(stats="mean (90% ci)"))
    assert "Error bars" not in notes(draw().intervals(visible=False))
    assert "Error bars" not in notes(draw(stats="mean"))
    said = notes(draw(relative_to="Placebo"))
    assert "Error bars = 95% CI for the comparison (" in said
    one = pd.DataFrame({"id": [1, 1], "week": [0, 2], "value": [3.0, 5.0]})
    plot = ts.plot.means(one, "value", x="week", id="id")
    note = "2 points have no error bar because of too few distinct values."
    assert note in plot.notes
    assert not marks(plot, "intervals")


@pytest.mark.parametrize("centre", ["mean", "median", "geometric mean"])
def test_the_level_stands_in_the_word_as_in_a_table(centre):
    plot = draw(stats=f"{centre} (90% ci)")
    want = alt().groupby(["group", "week"])["value"]
    for (group, week), three in found(plot).items():
        values = want.get_group((group, week)).dropna().to_numpy()
        right = ts.stat.describe(values, confidence=0.9)[f"{centre} ci"]
        assert three[1:] == pytest.approx([*right])
    (label,) = {p.panel.y.label for p in plot._layout_of().plots}
    assert label.endswith("(90% CI)")
    usual = draw(stats=f"{centre} (ci)")
    assert found(usual) != found(plot)


def test_the_level_of_a_difference_that_no_word_names():
    plot = draw(stats="mean", relative_to="Placebo", confidence=0.9)
    assert "Error bars = 90% CI for the comparison (" in notes(plot)
    same = draw(stats="mean (90% ci)", relative_to="Placebo")
    assert found(plot) == found(same)
    assert found(draw(relative_to="Placebo", confidence=0.9)) == found(same)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"confidence": 0.9}, r'the level stands in the word, stats="mean \(90% ci\)"'),
        ({"confidence": 0.9, "stats": "mean (sd)"}, r'stats="mean \(90% ci\)"'),
        ({"confidence": 0.9, "stats": "mean (95% ci)"}, "95% and 90% in one figure"),
        ({"confidence": 90, "stats": "mean (90% ci)"}, "proportion such as 0.95"),
        ({"stats": "mean (90% exact ci)"}, "leave 'exact' out: .mean .90% ci"),
        ({"stats": "mean (40% ci)"}, "is no level of an interval"),
    ],
)
def test_a_level_that_does_not_fit_stops(more, says):
    with pytest.raises(InputError, match=says):
        draw(**more)


def test_a_row_below_the_axis_has_the_level_of_its_word():
    few = alt()[lambda d: d["week"] <= 2]
    plot = draw(few).axis_table("mean (90% ci)")
    page = plot._layout_of()
    assert "Mean (90% CI)" in texts(page)
    row = texts(page, "axis_table")
    want = draw(few, stats="mean (90% ci)").axis_table("mean (ci)")
    assert row == texts(want._layout_of(), "axis_table")
    assert row != texts(draw(few).axis_table("mean (ci)")._layout_of(), "axis_table")


def test_panels_with_far_scales_have_their_own_axis():
    plot = draw(data("labs"), panels="test")
    alt_axis, alb_axis = (p.y.scale for p in plot._layout_of().plots[:2])
    assert alb_axis.low > alt_axis.high
    assert "The scale of the value axis differs between the panels." in plot.notes
    assert "differs" not in notes(plot.y_axis(shared=True))
    albumin = data("labs")[lambda d: d.test.str.startswith("Alb")]
    want = albumin.groupby(["group", "week"])["value"].mean()
    for (group, week), three in found(plot, 1).items():
        assert three[0] == pytest.approx(want[group, week])


def test_a_line_at_zero_for_a_change():
    def zero(plot):
        return [s for s in plot._layout_of().strokes if s.part == "reflines"]

    assert len(zero(draw(value="change"))) == 1
    assert not zero(draw())


def test_values_of_the_subjects_beside_the_means():
    plot = draw().add_points(y="value", alpha=0.3)
    each = [m for m in marks(plot, "points") if m.key]
    assert sum(len(m.x) for m in each) == alt()["value"].notna().sum()


# ---- what cannot be calculated


def test_a_geometric_mean_of_zero_is_not_drawn_and_the_note_says_why():
    table = pd.DataFrame(
        {
            "id": [1, 2, 3, 4] * 2, "week": [0] * 4 + [2] * 4, "arm": list("AABB") * 2,
            "value": [3.0, 5, 2, 8, 0, -1, 4, 9],
        }
    )  # fmt: skip
    more = {"x": "week", "id": "id", "by": "arm", "stats": "geometric mean (ci)"}
    said = "value: 1 value is 0 and 1 is negative; the logarithm is not defined. "
    note = said + "No geometric mean is shown there."
    for ref, count in ((None, 3), ("B", 1)):
        plot = ts.plot.means(table, "value", relative_to=ref, **more)
        assert note in plot.notes
        assert len(plot.numbers) == count
    assert "(t interval on the log scale, unequal variances)" in notes(plot)
    with pytest.raises(InputError, match=r"above 0\. value: 1 value is 0"):
        ts.plot.means(table[table["week"] == 2].query("arm == 'A'"), "value", **more)
    good = ts.plot.means(table[table["week"] == 0], "value", **more)
    assert "logarithm is" not in notes(good)


@pytest.mark.parametrize("wrong", ["mean (2 se)", "mean (3 sd)", "mean (1.96 se)"])
def test_a_multiple_of_the_bar_is_refused(wrong):
    with pytest.raises(InputError, match=r'one SE or one SD.*"mean \(ci\)"'):
        draw(stats=wrong)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"stats": "sd"}, "must begin with"),
        ({"stats": "mean (q1)"}, "gives no bar"),
        ({"relative_to": "Nobody"}, "Nobody"),
        ({"x": "day"}, "different values"),
        ({"x": "wek"}, "week"),
        ({"apart": "Week 2", "x": None}, "apart=.*x="),
        ({"confidence": 95}, "confidence"),
    ],
)
def test_clear_messages(more, says):
    with pytest.raises((InputError, TypeError), match=says):
        draw(**more)


def test_no_values():
    empty = alt().assign(value=np.nan)
    plot = draw(empty)
    assert "No values" in shown(plot)
    assert not faults(plot._layout_of())
    plot = draw(alt().iloc[:0])
    assert not faults(plot._layout_of())


@pytest.mark.parametrize("groups", [1, 3, 8])
@pytest.mark.parametrize("more", [{}, {"panels": "arm"}, {"legend": "right"}])
def test_readable_with_long_names(groups, more):
    rng = np.random.default_rng(1)
    rows = [
        (f"{g}-{s}", f"Group with a rather long name number {g + 1}", w,
         f"Follow-up visit after the end of number {w}", 10 + g + rng.normal())
        for g in range(groups) for s in range(6) for w in range(5)
    ]  # fmt: skip
    table = pd.DataFrame(rows, columns=["id", "arm", "week", "visit", "v"])
    if "panels" in more and groups == 8:
        table["arm"] = table["arm"].str[-1]
    legend = more.get("legend")
    more = {k: v for k, v in more.items() if k != "legend"}
    plot = ts.plot.means(table, "v", x="visit", id="id", by="arm", **more)
    plot = plot.axis_table("n", "mean (sd)") if not (more or legend) else plot
    if legend:
        plot = plot.legend(legend)
    assert not faults(plot._layout_of())


def test_an_arrow_stands_at_its_interval_also_if_groups_stand_close():
    rng = np.random.default_rng(3)
    table = pd.DataFrame(
        [{"id": f"{g}{i}", "arm": g, "week": w, "value": rng.normal(10, 3)}
         for g in "ABCDE" for i in range(6) for w in range(30)]
    )  # fmt: skip
    plot = ts.plot.means(table, "value", x="week", id="id", by="arm")
    page = plot.y_axis(limits=(9.5, 10.5)).layout(width=4)._layout_of()
    p = page.plots[0]
    lines = {
        round(float(x), 6)
        for m in p.marks if m.part == "intervals"
        for x in p.left + p.x.scale(m.x) * p.wide + m.aside
    }  # fmt: skip
    heads = {round(float(m.x[0]), 6) for m in page.marks if m.caps}
    assert heads
    assert heads <= lines


def test_what_stands_beside_the_last_place_of_the_axis_is_whole():
    pieces = []

    def look(figure, ax):
        ax = ax if isinstance(ax, list) else [ax]
        pieces.extend(line for one in ax for line in one.lines)

    draw().x_axis(limits=(2, 24)).customize(look)._repr_png_()
    assert pieces
    for line in pieces:
        if line.get_linestyle() in ("None", "none") or len(line.get_xdata()) == 2:
            clip, box = line.get_clip_box(), line.get_window_extent()
            if box.x1 < clip.x0 or box.x0 > clip.x1:
                continue  # beyond the axis
            assert clip.x0 <= box.x0, line
            assert box.x1 <= clip.x1, line


def test_a_group_alone_in_its_panel_stands_at_its_place():
    plot = draw(panels="group")
    assert {m.aside for p in plot._layout_of().plots for m in p.marks} == {0.0}


def test_an_empty_selection_has_a_log_axis_too():
    page = draw(alt().iloc[:0]).y_axis(scale="log")._layout_of()
    assert "No values" in texts(page)
    (one,) = [t for t in page.texts if t.part == "data_labels"]
    plot = page.plots[0]
    assert abs(one.y - plot.bottom - plot.high / 2) < 10


def test_uneven_times_are_written_as_they_are():
    table = pd.DataFrame({"hour": [0.5, 1, 2, 4, 8, 12.0], "value": range(6)})
    plot = ts.plot.means(table, "value", x="hour", stats="mean")
    assert [*ticks(plot)] == ["0.5", "2", "4", "8", "12"]


def test_a_group_without_subjects_in_a_panel_has_no_numbers_there():
    plot = draw(panels="group")
    here = shown(plot, "axis_table")
    assert "0" not in here
    many = sum(len(p.x.places) for p in plot._layout_of().plots)
    assert sum(t.isdigit() for t in here) == many
