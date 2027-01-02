"""Added points, lines and bars stand at the group and in the panel of their subject.

Every expected place is a number worked out by hand from the two small tables below.
The boxes of a visit share 0.82 of its room, which is 1 wide. So the middles of two
boxes are 0.205 to the left and to the right of the visit.
"""

import pandas as pd
import polars as pl
import pytest

import tabsummary as ts
from tabsummary._errors import InputError

PEOPLE = pd.DataFrame({
    "who": ["p1", "p2", "p3", "p4", "p5"],
    "arm": ["A", "A", "B", "B", "A"],
    "sex": ["F", "M", "F", "M", "F"],
    "safe": ["Y", "Y", "Y", "Y", "N"],
})  # fmt: skip
LAB = pd.DataFrame({
    "who": ["p1", "p2", "p3", "p4", "p5"] * 2,
    "visit": ["Start"] * 5 + ["Later"] * 5,
    "week": [0] * 5 + [4] * 5,
    "value": [50.0, 11, 12, 60, 70, 13, 14, 80, 15, 90],
    "flag": ["HIGH", "", "", "HIGH", "HIGH", "", "", "HIGH", "", "HIGH"],
})  # fmt: skip
"""High: p1 (A) at the start, p4 (B) at the start, p3 (B) later. p5 is not safe."""
HIGH = {"flag": "HIGH"}
VISITS = {"visit": ["Start", "Later"]}


def study(**more):
    words = {"id": "who", "by": "arm", "where": {"safe": "Y"}, **more}
    return ts.subject_data(PEOPLE, **words)


def added(plot, part="points"):
    """Panel, group, x and y of everything that was put in."""
    return sorted(
        (p.name, m.group, round(float(x), 3), float(y))
        for s in plot._spec.pictures() for p in s.panels for m in p.marks
        if m.part == part and m.key.startswith(("points-", "lines-"))
        for x, y in zip(m.x, m.y, strict=True)
    )  # fmt: skip


@pytest.mark.parametrize("kind", [pd.DataFrame, pl.from_pandas])
def test_at_the_box_of_the_group(kind):
    plot = study().plot.boxplot(kind(LAB), "value", x="visit", levels=VISITS)
    assert added(plot.add_points(where=HIGH, color="red")) == [
        ("", "A", -0.205, 50), ("", "B", 0.205, 60), ("", "B", 1.205, 80),
    ]  # fmt: skip


def test_subjects_that_are_not_in_the_study_are_not_mentioned():
    plot = study().plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    assert plot.add_points(where=HIGH).notes == plot.notes


def test_at_the_box_of_the_group_without_visits():
    later = LAB[LAB["week"] == 4]
    plot = study().plot.boxplot(later, "value").add_points(where={"value": ">=15"})
    assert added(plot) == [("", "", 1, 15), ("", "", 1, 80)]  # A stands at 0, B at 1


@pytest.mark.parametrize("figure", ["means", "lines"])
def test_on_the_line_of_the_group(figure):
    plot = getattr(study().plot, figure)(LAB, "value", x="week")
    assert added(plot.add_points(where=HIGH)) == [
        ("", "A", 0, 50), ("", "B", 0, 60), ("", "B", 4, 80),
    ]  # fmt: skip


def test_in_the_panel_of_the_subject():
    plot = study().plot.boxplot(LAB, "value", x="visit", panels="sex", levels=VISITS)
    assert added(plot.add_points(where=HIGH)) == [
        ("F", "A", -0.205, 50), ("F", "B", 1.205, 80), ("M", "B", 0.205, 60),
    ]  # fmt: skip


def test_in_the_panel_of_the_subject_in_other_figures():
    plot = study().plot.scatter(LAB, "week", "value", panels="arm")
    assert added(plot.add_points(where=HIGH)) == [
        ("A", "", 0, 50), ("B", "", 0, 60), ("B", "", 4, 80),
    ]  # fmt: skip


NAMES = {"arm": {"Any": "!=", "Placebo": "A", "Drug": "B"}}


def test_the_group_has_the_name_that_the_study_gives_it():
    """A point stands at every group that holds it: at its own, and at all together."""
    plot = study(levels=NAMES).plot.means(LAB, "value", x="week")
    assert added(plot.add_points(where=HIGH)) == [
        ("", "Any", 0, 50), ("", "Any", 0, 60), ("", "Any", 4, 80),
        ("", "Drug", 0, 60), ("", "Drug", 4, 80), ("", "Placebo", 0, 50),
    ]  # fmt: skip


@pytest.mark.parametrize("data", [(), (LAB.drop(columns="week"),)])
def test_a_box_of_all_groups_has_the_points_of_all(data):
    """Three boxes of a visit share 0.82, so their middles are 0.82 / 3 apart."""
    plot = study(levels=NAMES).plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    one = plot.add_points(*data, y="value", where=HIGH)
    far = round(0.82 / 3, 3)
    assert added(one) == [
        ("", "Any", -far, 50), ("", "Any", -far, 60),
        ("", "Any", round(1 - far, 3), 80), ("", "Drug", far, 60),
        ("", "Drug", round(1 + far, 3), 80), ("", "Placebo", 0, 50),
    ]  # fmt: skip
    hidden = [n for n in one.notes if "added point" in n]
    assert hidden == (
        ["Not shown: 2 added points of a group or a place that the figure lacks."]
        if data else []
    )  # fmt: skip


def test_a_line_and_a_bar_stand_at_their_own_group_alone():
    """A line through the values of all subjects would jump from one to the other."""
    plot = study(levels=NAMES).plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    some = LAB[LAB["who"].isin(["p1", "p3"])]
    lines = added(plot.add_line(some, y="value"), "lines")
    assert {g for _, g, _, _ in lines} == {"Placebo", "Drug"}


def test_where_takes_the_columns_of_the_subjects():
    plot = study().plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    women = [("", "A", -0.205, 50), ("", "B", 1.205, 80)]
    assert added(plot.add_points(where={**HIGH, "sex": "F"})) == women
    assert added(plot.add_points(LAB, y="value", where={**HIGH, "sex": "F"})) == women
    assert added(plot.add_points(where={"arm": "B", "value": ">=60"})) == [
        ("", "B", 0.205, 60), ("", "B", 1.205, 80),
    ]  # fmt: skip
    with pytest.raises(InputError, match="there is no variable 'sax'"):
        plot.add_points(where={"sax": "F"})
    bare = ts.plot.boxplot(LAB, "value", x="visit")
    with pytest.raises(InputError, match="there is no variable 'sex'"):
        bare.add_points(where={"sex": "F"})


def test_where_on_pages_takes_the_columns_of_the_subjects():
    plot = study().plot.means(LAB, "value", x="week", pages="sex")
    one = plot.add_points(where={"arm": "B", "value": ">=60"})
    assert pages(one) == [[("", "B", 4, 80)], [("", "B", 0, 60)]]


@pytest.mark.parametrize("make", [
    lambda table, **how: ts.plot.means(table, "value", x="week", by="arm", **how),
    lambda table, **how: ts.plot.boxplot(table, "value", x="week", by="arm", **how),
])  # fmt: skip
@pytest.mark.parametrize("add", ["add_bars", "add_points"])
def test_new_marks_stand_in_the_order_of_the_groups(make, add):
    order = ["Z", "A", "M"]
    table = pd.DataFrame([
        {"arm": arm, "week": week, "value": 5.0 + i + week}
        for arm in order for week in (0, 4) for i in range(3)
    ])  # fmt: skip
    means = table.groupby(["arm", "week"], as_index=False)["value"].mean()
    plot = getattr(make(table, levels={"arm": order}), add)(means, y="value")
    marks = [m for m in plot._spec.panels[0].marks if m.key.startswith(add[4:])]
    left = {m.group: float(m.x[0]) for m in marks if m.part == add[4:]}
    assert [*left] == order
    if add == "add_bars":
        assert sorted(left, key=left.get) == order


def test_two_columns_of_groups():
    plot = study(by=["arm", "sex"]).plot.means(LAB, "value", x="week")
    assert added(plot.add_points(where=HIGH)) == [
        ("", "A, F", 0, 50), ("", "B, F", 4, 80), ("", "B, M", 0, 60),
    ]  # fmt: skip


def test_two_columns_of_groups_in_one_table():
    table = LAB.merge(PEOPLE)
    plot = ts.plot.boxplot(
        table[table["week"] == 0], "value", by=["arm", "sex"], id="who"
    )  # fmt: skip
    assert added(plot.add_points(where={"value": ">=60"})) == [
        ("", "", 0, 70), ("", "", 3, 60),
    ]  # fmt: skip


def test_the_table_of_the_subjects_wins_over_an_empty_cell():
    """The figure counts such a row in the group of its subject, and so do we."""
    lab = LAB.merge(PEOPLE[["who", "arm"]])
    lab.loc[lab["value"] == 50, "arm"] = None
    plot = study().plot.means(lab, "value", x="week").add_points(where=HIGH)
    assert ("", "A", 0, 50) in added(plot)


def test_rows_of_another_table_find_their_subject():
    plot = study().plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    some = LAB[LAB["flag"] == "HIGH"].drop(columns="week")
    one = plot.add_points(some, y="value")
    assert added(one) == [
        ("", "A", -0.205, 50), ("", "B", 0.205, 60), ("", "B", 1.205, 80),
    ]  # fmt: skip
    assert any(n.startswith("Not shown: 2 added points") for n in one.notes)


def test_rows_of_another_table_without_subjects_stay_in_the_middle():
    plot = study().plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    own = pd.DataFrame({"visit": ["Start", "Later"], "value": [20.0, 30.0]})
    assert added(plot.add_points(own, y="value")) == [("", "", 0, 20), ("", "", 1, 30)]


def test_a_line_through_the_values_of_a_subject():
    plot = study().plot.boxplot(LAB, "value", x="visit", levels=VISITS)
    some = LAB[LAB["who"].isin(["p1", "p3"])]
    assert added(plot.add_line(some, y="value"), "lines") == [
        ("", "A", -0.205, 50), ("", "A", 0.795, 13),
        ("", "B", 0.205, 12), ("", "B", 1.205, 80),
    ]  # fmt: skip


def test_bars_for_the_values_of_a_subject():
    """Weeks 0 and 4: two bars share 0.8 of 4, so each is 1.6 wide."""
    plot = study().plot.means(LAB, "value", x="week")
    some = LAB[LAB["who"].isin(["p1", "p3"])]
    marks = plot.add_bars(some, y="value")._spec.panels[0].marks
    bars = [
        (m.group, round(float(a), 3), round(float(b), 3), float(y))
        for m in marks if m.key.startswith("bars-")
        for a, b, y in zip(m.x, m.x2, m.y2, strict=True)
    ]  # fmt: skip
    assert bars == [
        ("A", -1.6, 0, 50), ("A", 2.4, 4, 13), ("B", 0, 1.6, 12), ("B", 4, 5.6, 80),
    ]  # fmt: skip


def test_bars_in_a_figure_whose_visits_have_names():
    lab = LAB.replace({"visit": {"Start": "Baseline", "Later": "Week 4"}})
    plot = study().plot.means(lab, "value", x="visit")
    bars = plot.add_bars(lab[lab["who"].isin(["p1", "p3"])], y="value")
    assert bars._bytes("svg")


def test_in_a_crossover_every_row_must_name_the_group():
    two = pd.DataFrame({"who": ["a", "a", "b", "b"], "arm": ["A", "B", "A", "B"]})
    lab = two.assign(value=[1.0, 2, 3, 4], visit="Start")
    subjects = ts.subject_data(two, id="who", by="arm", crossover=True)
    plot = subjects.plot.boxplot(lab, "value")
    one = plot.add_points(where={"value": ">=3"})
    assert added(one) == [("", "", 0, 3), ("", "", 1, 4)]
    with pytest.raises(InputError, match="more than one arm, so every row must say"):
        plot.add_points(lab.drop(columns="arm"), y="value")


def test_a_panel_keeps_its_own_scale():
    """The points of the other panel have other units."""
    small = LAB.assign(value=LAB["value"] / 1000, test="small")
    lab = pd.concat([LAB.assign(test="large"), small])
    plot = study().plot.boxplot(lab, "value", x="visit", panels="test", levels=VISITS)

    def scales(plot):
        return [(q.y.scale.low, q.y.scale.high) for q in plot._layout_of().plots]

    assert scales(plot.add_points(where={"value": ">40"})) == scales(plot)
    assert scales(plot.add_points(where=HIGH)) == scales(plot)
    assert scales(plot)[1][1] < 0.1


# ---- on pages


def pages(plot):
    return [added(plot._with(_spec=s)) for s in plot._spec.pictures()]


def test_each_page_has_the_points_of_its_rows():
    plot = study().plot.boxplot(LAB, "value", x="visit", pages="sex", levels=VISITS)
    one = plot.add_points(where=HIGH, color="red", label="High")
    assert pages(one) == [
        [("", "A", -0.205, 50), ("", "B", 1.205, 80)], [("", "B", 0.205, 60)],
    ]  # fmt: skip
    looks = [one._with(_spec=s)._looks() for s in one._spec.pictures()]
    keys = {m.key for s in one._spec.pictures() for p in s.panels for m in p.marks}
    (key,) = (k for k in keys if k.startswith("points-"))
    assert {look.words("points", key=key)["color"] for look in looks} == {"red"}


def test_pages_with_one_table():
    table = LAB.merge(PEOPLE)
    plot = ts.plot.means(table, "value", x="week", by="arm", id="who", pages="sex")
    assert pages(plot.add_points(where={"value": ">=60"})) == [
        [("", "A", 0, 70), ("", "A", 4, 90), ("", "B", 4, 80)], [("", "B", 0, 60)],
    ]  # fmt: skip


def test_a_page_without_such_rows_says_nothing(recwarn):
    plot = study().plot.means(LAB, "value", x="week", pages="sex")
    assert pages(plot.add_points(where={"value": 80})) == [[("", "B", 4, 80)], []]
    assert not recwarn.list


def test_no_page_has_such_rows():
    plot = study().plot.means(LAB, "value", x="week", pages="sex")
    with pytest.warns(UserWarning, match="where= fits no row") as said:
        one = plot.add_points(where={"value": ">1000"})
    assert pages(one) == [[], []] and len(said) == 1


def test_a_group_has_one_color_on_all_pages():
    lab = LAB.assign(kind=["a", "b", "b", "a", "b"] * 2)
    plot = ts.plot.scatter(lab, "week", "value", pages="kind")
    one = plot.add_points(where={"value": ">10"}, by="who")
    own = {(e.group, e.own["color"]) for s in one._spec.pictures()
           for e in s.entries if e.part == "points" and e.group != "All"}  # fmt: skip
    assert len(own) == len({g for g, _ in own}) == len({c for _, c in own}) == 5


def test_a_part_that_only_the_second_page_has_can_be_changed():
    plot = ts.plot.histogram(LAB.merge(PEOPLE), "value", pages="sex")
    one = plot.add_points(where={"value": 60}, x="value", y="value")
    assert pages(one) == [[], [("", "", 60, 60)]]
    assert one.points(markersize=9)._bytes("svg")


def test_pages_take_no_data_of_their_own():
    plot = study().plot.means(LAB, "value", x="week", pages="sex")
    with pytest.raises(InputError, match="with pages= it takes no data of its own"):
        plot.add_points(LAB, y="value")
