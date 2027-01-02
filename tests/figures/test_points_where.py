"""``.add_points(where=)``: some of the values of the figure, in another look."""

import numpy as np
import pandas as pd
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary._errors import InputError

VALUES = pd.DataFrame({
    "who": [f"{g}{i}" for g in "AB" for _ in range(3) for i in range(8)],
    "arm": [g for g in "AB" for _ in range(24)],
    "visit": [v for _ in "AB" for v in ("Start", "Week 4", "Week 8") for _ in range(8)],
    "week": [v for _ in "AB" for v in (0, 4, 8) for _ in range(8)],
    "value": [10.0 + 3 * i + 2 * j for j in range(6) for i in range(8)],
})  # fmt: skip
VALUES["flag"] = np.where(VALUES["value"] > 36, "HIGH", "NORMAL")
HIGH = VALUES[VALUES["flag"] == "HIGH"]


def added(plot):
    """The places of the points that were put in."""
    marks = [m for p in plot._spec.panels for m in p.marks]
    return sorted(
        (float(x), float(y))
        for m in marks if m.part == "points" and m.key.startswith("points-")
        for x, y in zip(m.x, m.y, strict=True)
    )  # fmt: skip


@pytest.mark.parametrize(
    "plot",
    [
        ts.plot.boxplot(VALUES, "value", x="visit", by="arm", id="who"),
        ts.plot.boxplot(VALUES, "value", by="arm"),
        ts.plot.means(VALUES, "value", x="week", by="arm", id="who"),
        ts.plot.lines(VALUES, "value", x="week", by="arm", id="who"),
    ],
    ids=["boxplot", "one box", "means", "lines"],
)
def test_where_chooses_among_the_values_of_the_figure(plot):
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    two = plot.add_points(HIGH, y="value", color="red")
    assert added(one) == added(two)
    assert len(added(one)) == len(HIGH)
    assert not faults(one._layout_of())


def test_in_a_scatter_plot_both_columns_are_known():
    plot = ts.plot.scatter(VALUES, "week", "value")
    one = plot.add_points(where={"flag": "HIGH"}, color="red", label="High")
    assert added(one) == sorted(zip(HIGH["week"], HIGH["value"], strict=True))
    assert "High" in texts(one._layout_of(), "legend")


def test_where_chooses_rows_of_other_data_too():
    plot = ts.plot.scatter(VALUES, "week", "value")
    other = VALUES.assign(value=VALUES["value"] + 1)
    one = plot.add_points(other, x="week", y="value", where={"flag": "HIGH"})
    assert [y for _, y in added(one)] != [] and len(added(one)) == len(HIGH)


def test_no_row_changes_nothing_and_says_so():
    plot = ts.plot.scatter(VALUES, "week", "value")
    with pytest.warns(UserWarning, match="where= fits no row"):
        one = plot.add_points(where={"value": ">1000"}, color="red", label="High")
    assert one._bytes("svg") == plot._bytes("svg")


def test_rows_of_a_visit_that_is_not_shown_stay_out():
    shown = {"visit": ["Start", "Week 8"]}
    plot = ts.plot.boxplot(VALUES, "value", x="visit", by="arm", levels=shown)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    assert len(added(one)) == int((HIGH["visit"] != "Week 4").sum())


def test_a_figure_of_other_numbers_needs_the_column():
    plot = ts.plot.histogram(VALUES, "value")
    with pytest.raises(InputError, match="name the variable with the values, y="):
        plot.add_points(where={"flag": "HIGH"})


def test_a_wrong_column_in_where_is_an_error():
    plot = ts.plot.scatter(VALUES, "week", "value")
    with pytest.raises(InputError, match="there is no variable 'flags'"):
        plot.add_points(where={"flags": "HIGH"})


@pytest.mark.parametrize("figure", [ts.plot.boxplot, ts.plot.means])
def test_names_from_levels_are_those_of_the_points_too(figure):
    levels = {
        "arm": {"Placebo": "A", "Drug": "B"},
        "visit": {"BL": "Start", "W8": "Week 8"},
    }
    data = VALUES.sample(frac=1, random_state=1)
    plot = figure(data, "value", x="visit", by="arm", id="who", levels=levels)
    one = plot.add_points(where={"flag": "HIGH", "arm": "B"}, color="red")
    shown = HIGH[(HIGH["visit"] != "Week 4") & (HIGH["arm"] == "B")]
    assert sorted(y for _, y in added(one)) == sorted(shown["value"])
    lost = int((HIGH["arm"] == "B").sum()) - len(shown)
    assert any(n.startswith(f"Not shown: {lost} added point") for n in one.notes)


def expected(rows, place):
    """The points at their groups and again at all groups together."""
    own = [(place[g], v) for g, v in zip(rows["arm"], rows["value"], strict=True)]
    return sorted([*own, *((place["Total"], v) for v in rows["value"])])


@pytest.mark.parametrize("name", ["Total", "Everybody"])
def test_the_box_of_total_has_the_points_of_all(name):
    total = name if name != "Total" else True
    plot = ts.plot.boxplot(VALUES, "value", by="arm", total=total)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    assert added(one) == expected(HIGH, {"A": 0, "B": 1, "Total": 2})
    assert not any("Not shown" in n for n in one.notes)


@pytest.mark.parametrize("figure", [ts.plot.boxplot, ts.plot.means])
def test_total_has_the_points_of_all_at_each_visit(figure):
    plot = figure(VALUES, "value", x="visit", by="arm", id="who", total=True)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    marks = [m for m in one._spec.panels[0].marks if m.key.startswith("points-")]
    by_group = {m.group: sorted(m.y) for m in marks}
    assert by_group["Total"] == sorted(HIGH["value"])
    for arm, rows in HIGH.groupby("arm"):
        assert by_group[arm] == sorted(rows["value"])


def test_total_has_the_points_of_all_in_every_figure_of_a_study():
    people = VALUES[["who", "arm"]].drop_duplicates()
    people["sex"] = ["F", "M"] * 8
    sex = dict(zip(people["who"], people["sex"], strict=True))
    study = ts.subject_data(people, id="who", by=["arm", "sex"])
    records = VALUES.drop(columns="arm")
    records = records[records["week"] == 8]
    plot = study.plot.boxplot(records, "value", total=True)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    high = HIGH[HIGH["week"] == 8]
    place = {"A": 0, "B": 2, "Total": 4}
    wanted = [
        (place[g] + "FM".index(sex[w]), v)
        for w, arm, v in zip(high["who"], high["arm"], high["value"], strict=True)
        for g in (arm, "Total")
    ]
    assert added(one) == sorted(wanted)


def test_on_pages_total_has_the_points_of_its_page():
    data = VALUES.assign(sex=np.where(VALUES["who"].str[1:].astype(int) % 2, "F", "M"))
    plot = ts.plot.boxplot(data, "value", by="arm", pages="sex", total=True)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    for page, sex in zip(one._pages(), "FM", strict=True):
        rows = data[(data["sex"] == sex) & (data["flag"] == "HIGH")]
        assert added(page) == expected(rows, {"A": 0, "B": 1, "Total": 2})


def test_a_row_without_a_group_of_the_figure_is_not_in_total():
    plot = ts.plot.boxplot(VALUES, "value", by="arm", levels={"arm": ["B"]}, total=True)
    one = plot.add_points(where={"value": ">20"}, color="red")
    above = VALUES[VALUES["value"] > 20]
    rows = above[above["arm"] == "B"]
    assert len(above) > len(rows)  # some of A, which the figure leaves out
    assert added(one) == expected(rows, {"B": 0, "Total": 1})


def test_a_panel_of_all_groups_has_each_point_once():
    people = VALUES[VALUES["week"] == 8]
    plot = ts.plot.bars(
        people, "flag", one_row_per_subject=True, by="arm", panels="arm", total=True
    )
    one = plot.add_points(y="value", where={"flag": "HIGH"}, color="red")
    rows = HIGH[HIGH["week"] == 8]
    assert sorted(y for _, y in added(one)) == sorted([*rows["value"]] * 2)


def test_a_panel_of_a_joined_group_has_the_points_of_all_its_subjects():
    levels = {"arm": {"Any": ["A", "B"], "B": "B"}}
    people = VALUES[VALUES["week"] == 8]
    plot = ts.plot.bars(people, "flag", one_row_per_subject=True, by="arm",
    panels="arm", levels=levels,
                        total=True)  # fmt: skip
    one = plot.add_points(y="value", where={"flag": "HIGH"}, color="red")
    found = {
        p.name: sorted(y for m in p.marks if m.key.startswith("points-") for y in m.y)
        for p in one._spec.panels
    }
    rows = HIGH[HIGH["week"] == 8]
    every, own = sorted(rows["value"]), sorted(rows[rows["arm"] == "B"]["value"])
    assert found == {"Any": every, "B": own, "Total": every}


def test_a_dose_that_is_the_group_too_keeps_its_place():
    data = pd.DataFrame({"dose": [0, 0, 10, 10, 20, 20], "value": [1, 2, 3, 4, 5, 6]})
    plot = ts.plot.dose_response(data, "value", x="dose", by="dose", total=True)
    one = plot.add_points(y="value", where={"value": ">=4"}, color="red")
    marks = [m for m in one._spec.panels[0].marks if m.key.startswith("points-")]
    assert {m.group: [*zip(m.x, m.y, strict=True)] for m in marks} == {
        "10": [(10, 4)], "20": [(20, 5), (20, 6)],
        "Total": [(10, 4), (20, 5), (20, 6)],
    }  # fmt: skip


def test_a_point_of_total_hides_no_other_point():
    """On curves all groups stand at one place, so a second symbol would hide one."""
    plot = ts.plot.ecdf(VALUES, "value", by="arm", total=True)
    one = plot.add_points(x="value", y="week", by="arm", where={"flag": "HIGH"})
    assert len(added(one)) == len(HIGH)


def test_the_page_of_all_groups_has_each_point_once():
    people = VALUES[["who", "arm"]].drop_duplicates()
    study = ts.subject_data(people, id="who", by="arm")
    records = VALUES.drop(columns="arm")
    plot = study.plot.boxplot(records, "value", x="visit", pages="arm", total=True)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    found = [sorted(y for _, y in added(page)) for page in one._pages()]
    arms = [HIGH[HIGH["arm"] == g]["value"] for g in "AB"]
    assert found == [sorted(v) for v in (*arms, HIGH["value"])]


PEOPLE = VALUES[["who", "arm"]].drop_duplicates()
PEOPLE["sex"] = ["F", "M"] * 8
RECORDS = VALUES.drop(columns="arm")
LAST = {"week": 8}


def of_pages(plot):
    return [sorted(y for _, y in added(page)) for page in plot._pages()]


def values(rows, **chosen):
    """The high values of week 8 of these subjects, from pandas."""
    rows = rows.merge(PEOPLE[["who", "sex"]], on="who")
    for name, value in {**LAST, **chosen}.items():
        rows = rows[rows[name] == value]
    return sorted(rows["value"])


@pytest.mark.parametrize("words", [{}, {"x": "visit"}])
@pytest.mark.parametrize("figure", ["boxplot", "means"])
def test_the_pages_of_the_groups_and_of_all_need_no_x(figure, words):
    study = ts.subject_data(PEOPLE, id="who", by="arm")
    words = words if figure == "boxplot" else {"x": "visit"}
    plot = getattr(study.plot, figure)(
        RECORDS, "value", where=LAST, pages="arm", total=True, **words
    )
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    a, b, every = values(HIGH, arm="A"), values(HIGH, arm="B"), values(HIGH)
    assert of_pages(one) == [a, b, every] and len(every) == len(a) + len(b)
    last = [m for m in one._pages()[-1]._spec.panels[0].marks if m.key]
    assert [m.group for m in last] == [""] if not words else ["Total"]


@pytest.mark.parametrize("pages", ["arm", "sex"])
def test_the_page_of_all_with_two_columns_of_groups(pages):
    study = ts.subject_data(PEOPLE, id="who", by=["arm", "sex"])
    plot = study.plot.boxplot(RECORDS, "value", where=LAST, pages=pages, total=True)
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    other, names = ("sex", "FM") if pages == "arm" else ("arm", "AB")
    place = {name: i for i, name in enumerate(names)}
    data = HIGH[HIGH["week"] == 8].merge(PEOPLE[["who", "sex"]], on="who")
    for page, name in zip(one._pages(), [*PEOPLE[pages].unique(), None], strict=True):
        rows = data if name is None else data[data[pages] == name]
        wanted = zip(rows[other].map(place), rows["value"], strict=True)
        assert added(page) == sorted(wanted)


def test_the_page_of_a_joined_group_has_the_points_of_its_subjects():
    levels = {"arm": {"Any": ["A", "B"], "Only B": "B"}}
    study = ts.subject_data(PEOPLE, id="who", by="arm", levels=levels)
    plot = study.plot.boxplot(RECORDS, "value", where=LAST, pages="arm")
    one = plot.add_points(where={"flag": "HIGH"}, color="red")
    assert of_pages(one) == [values(HIGH), values(HIGH, arm="B")]


@pytest.mark.parametrize("words", [{}, {"x": "visit"}])
@pytest.mark.parametrize("levels", [None, {"arm": {"Any": ["A", "B"], "B": "B"}}])
def test_every_box_of_a_panel_has_the_points_of_its_values(levels, words):
    """In the panel of B stand a box of B and the same values again at Total."""
    study = ts.subject_data(PEOPLE, id="who", by="arm", levels=levels)
    plot = study.plot.boxplot(
        RECORDS, "value", where=LAST, panels="arm", total=True, **words
    )
    one = plot.add_points(where={"value": ">0"}, color="red")
    place = {g: i for i, g in enumerate(one._spec.groups)}
    wide = 0.82 / len(place)
    found = {}
    for panel in one._spec.panels:
        for m in panel.marks:
            if m.key.startswith("points-"):
                for x in m.x:
                    at = m.group or [*place][round(x)]
                    spot = (place[at] - (len(place) - 1) / 2) * wide
                    assert not words or x == pytest.approx(spot)
                    found[panel.name, at] = found.get((panel.name, at), 0) + 1
    assert found == {(r["panel"], r["group"]): r["n"] for r in plot._spec.numbers}
    assert not any("Not shown" in n for n in one.notes)


@pytest.mark.parametrize("figure", ["boxplot", "means"])
@pytest.mark.parametrize("words", [{"total": True}, {"total": True, "panels": "arm"}])
@pytest.mark.parametrize("levels", [None, {"arm": {"Any": "!=", "Pbo": "A"}}])
def test_own_data_with_the_groups_give_the_same_picture(figure, words, levels):
    study = ts.subject_data(PEOPLE, id="who", by="arm", levels=levels)
    plot = getattr(study.plot, figure)(RECORDS, "value", x="visit", **words)
    bare = plot.add_points(HIGH.drop(columns="arm"), y="value", color="red")
    full = plot.add_points(HIGH, y="value", color="red")
    assert added(full) == added(bare) and len(added(bare)) >= 2 * len(HIGH)
    assert full._bytes("svg") == bare._bytes("svg")


@pytest.mark.parametrize("figure", ["boxplot", "means"])
def test_own_data_with_the_id_are_values_of_the_subjects(figure):
    """Without it, nobody knows if a row is a value or the mean of a group."""
    make, words = getattr(ts.plot, figure), {"x": "visit", "by": "arm", "total": True}
    plot = make(VALUES, "value", id="who", **words)
    mine, none = HIGH, HIGH.drop(columns="who")
    assert added(plot.add_points(mine, y="value")) == added(
        plot.add_points(where={"flag": "HIGH"})
    )
    assert len(added(plot.add_points(none, y="value"))) == len(HIGH)


def test_own_data_may_have_the_names_of_the_figure():
    levels = {"arm": {"Placebo": "A", "Drug": "B"}}
    study = ts.subject_data(PEOPLE, id="who", by="arm", levels=levels)
    plot = study.plot.boxplot(RECORDS, "value", where=LAST, total=True)
    named = HIGH.assign(arm=HIGH["arm"].map({"A": "Placebo", "B": "Drug"}))
    one = plot.add_points(named, y="value", where=LAST)
    assert added(one) == added(plot.add_points(HIGH, y="value", where=LAST))
    assert len(added(one)) == 2 * len(values(HIGH))


def test_numbers_of_whole_groups_stay_at_their_group():
    """A mean of A is no value of a subject, so it is none of Total."""
    plot = ts.plot.boxplot(VALUES, "value", by="arm", id="who", total=True,
                           where=LAST)  # fmt: skip
    means = pd.DataFrame({"arm": ["A", "B", "Total"], "mean": [20.0, 30.0, 25.0]})
    assert added(plot.add_points(means, y="mean")) == [(0, 20), (1, 30), (2, 25)]


def drawn(plot):
    """The values of the points that were put in, as they are drawn."""
    marks = plot._layout_of().plots[0].marks
    return sorted(y for m in marks if m.key and m.part == "points" for y in m.y)


@pytest.mark.parametrize("x", ["visit", "week"])
def test_where_all_groups_share_a_place_each_point_is_drawn_once(x):
    near = VALUES.assign(week=VALUES["week"].replace({4: 0.1, 8: 400}))
    plot = ts.plot.concentration(near, "value", x="week", by="arm", total=True)
    assert drawn(plot.add_points(where={"flag": "HIGH"})) == sorted(HIGH["value"])
    plot = ts.plot.means(VALUES, "value", x=x, by="arm", total=True, stats="mean")
    assert drawn(plot.add_points(where={"flag": "HIGH"})) == sorted(HIGH["value"])


def test_where_the_groups_have_room_total_has_its_points():
    plot = ts.plot.concentration(VALUES, "value", x="week", by="arm", total=True)
    one = plot.add_points(where={"flag": "HIGH"})
    assert drawn(one) == sorted([*HIGH["value"]] * 2)


def test_two_subjects_with_one_value_at_one_place_are_both_drawn():
    data = pd.DataFrame({"arm": [*"AABB"], "t": [0, 9] * 2, "value": [1.0, 2, 1, 3]})
    plot = ts.plot.means(data, "value", x="t", by="arm", total=True, stats="mean")
    assert drawn(plot.add_points(where={"value": "<=1"})) == [1, 1]
