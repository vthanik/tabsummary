"""The counts of bars, heatmap, radar, dots, butterfly and volcano.

Each number is counted here once more with pandas. The table with the same subjects
must show it too: a figure and a table of one report never differ.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import ordered

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low", "High"]
SEVERITY = ["MILD", "MODERATE", "SEVERE"]
CLASSES = {
    "Rash": "Skin",
    "Itch": "Skin",
    "Nausea": "Gut",
    "Pain": "Gut",
    "Cough": "Lung",
}
Counts = dict[tuple[str, ...], tuple[int, int]]


def made(empty: float = 0.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """45 subjects, some without an event, and many with the same event twice."""
    rng = np.random.default_rng(7)
    people = pd.DataFrame(
        {
            "id": [f"S{i:02d}" for i in range(45)],
            "arm": rng.choice(ARMS, 45, p=[0.5, 0.3, 0.2]),
            "sex": rng.choice(["F", "M"], 45),
        }
    )
    # The last ten have no event
    who = rng.integers(0, 35, 130)
    terms = rng.choice([*CLASSES], 130, p=[0.35, 0.25, 0.2, 0.15, 0.05])
    events = pd.DataFrame(
        {
            "id": people["id"].to_numpy()[who],
            "class": [CLASSES[t] for t in terms],
            "term": terms,
            "severity": rng.choice(SEVERITY, 130, p=[0.5, 0.3, 0.2]),
            "visit": np.where(
                terms == "Cough", "Week 4", rng.choice(["Week 2", "Week 4"], 130)
            ),
        }
    )
    events.loc[rng.random(130) < empty, "term"] = None
    return people, events


PEOPLE, EVENTS = made()
GAPS = made(empty=0.15)[1]
SAID = {"id": "id", "by": "arm", "subject_data": PEOPLE, "levels": {"arm": ARMS}}
SIZES = PEOPLE["arm"].value_counts()
WITH = EVENTS.merge(PEOPLE, on="id")


def counted(rows: pd.DataFrame, by: list[str], whole: pd.Series = SIZES) -> Counts:
    """Different subjects of each arm, for each value of ``by``."""
    found = rows.groupby([*by, "arm"])["id"].nunique()
    lines = rows[by].drop_duplicates().itertuples(index=False)
    return {
        (*line, arm): (int(found.get((*line, arm), 0)), int(whole.get(arm, 0)))
        for line in lines
        for arm in ARMS
    }


def drawn(figure, *names: str) -> Counts:
    """The same from the numbers of a figure."""
    numbers = figure.numbers
    if isinstance(numbers, pl.DataFrame):
        numbers = numbers.to_pandas()
    keys = numbers[[*names, "group"]].itertuples(index=False, name=None)
    both = zip(numbers["n"].astype(int), numbers["N"].astype(int), strict=True)
    return dict(zip(keys, both, strict=True))


def in_table(table, *names: str) -> Counts:
    """The same from the numbers of a table. ``within`` is ``"class = Skin"`` there."""
    n = table.numbers[table.numbers["statistic"] == "n"]
    n = n.assign(within=n["within"].str.split(" = ").str[-1])
    keys = n[[*names, "group"]].itertuples(index=False, name=None)
    both = zip(n["count"].astype(int), n["denominator"].astype(int), strict=True)
    return dict(zip(keys, both, strict=True))


def order(names: Iterable[str]) -> list[str]:
    return [*dict.fromkeys(names)]


def study(**more):
    return ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS}, **more)


@pytest.mark.parametrize("name", ["bars", "radar", "dots", "volcano"])
def test_a_subject_counts_once_for_each_event(name):
    more = {"reference": "Placebo"} if name == "volcano" else {}
    figure = getattr(ts.plot, name)(EVENTS, "term", **SAID, **more)
    assert drawn(figure, "name") == counted(WITH, ["term"])
    assert (
        len(WITH) > WITH.drop_duplicates(["id", "term"]).shape[0]
    )  # many have it twice


def test_heatmap_and_butterfly_count_the_same():
    want = counted(WITH, ["term"])
    heatmap = ts.plot.heatmap(EVENTS, "term", **SAID).numbers
    shown = zip(heatmap["row"], heatmap["column"], heatmap["value"], strict=True)
    assert {(row, arm): percent for row, arm, percent in shown} == pytest.approx(
        {key: 100 * n / whole for key, (n, whole) in want.items()}
    )
    two = {**SAID, "levels": {"arm": ["Placebo", "High"]}}
    butterfly = ts.plot.butterfly(EVENTS, "term", **two)
    assert drawn(butterfly, "name") == {k: v for k, v in want.items() if k[1] != "Low"}


def test_a_figure_and_a_table_show_the_same_counts():
    figure = ts.plot.bars(EVENTS, "term", **SAID)
    assert drawn(figure, "name") == in_table(
        study().table(EVENTS).add_count("term"), "level"
    )


def test_each_panel_has_its_own_counts():
    """Cough stands only in Week 4: the panel of Week 2 has no line for it."""
    figure = ts.plot.bars(EVENTS, "term", **SAID, panels="visit")
    found = drawn(figure, "panel", "name")
    seen = {
        key: both
        for key, both in found.items()
        if key in counted(WITH, ["visit", "term"])
    }
    assert seen == counted(WITH, ["visit", "term"])
    assert all(found[key][0] == 0 for key in {*found} - {*seen})
    table = study().table(EVENTS, row_groups="visit").add_count("term")
    assert seen == in_table(table, "within", "level")


def test_a_class_counts_a_subject_once():
    """Somebody with a rash and an itch is one subject of the class Skin."""
    figure = ts.plot.dots(EVENTS, "term", **SAID, row_groups="class")
    assert drawn(figure, "row_group", "name") == counted(WITH, ["class", "term"])
    lines = ts.plot._terms.read_terms("dots", EVENTS, "term", SAID, heading="class")
    found = {
        (line.name, arm): (count.n, count.denominator)
        for line in lines[0].lines
        if line.is_heading
        for arm, count in line.counts.items()
    }
    assert found == counted(WITH, ["class"])
    table = study().table(EVENTS).add_count("term", inside="class")
    shown = {
        key: both for key, both in in_table(table, "within", "level").items() if key[0]
    }
    assert drawn(figure, "row_group", "name") == shown


def test_stack_counts_each_subject_at_the_highest_level():
    figure = ts.plot.bars(EVENTS, "term", **SAID, stack="severity")
    rank = WITH["severity"].map(SEVERITY.index)
    highest = WITH.loc[rank.groupby([WITH["id"], WITH["term"]]).idxmax()]
    want = counted(highest, ["term", "severity"])
    found = drawn(figure, "name", "part")
    assert {key: found[key] for key in want} == want
    assert all(found[key][0] == 0 for key in {*found} - {*want})
    table = study().table(EVENTS, per_subject={"severity": SEVERITY})
    table = table.add_count("severity", inside="term")
    shown = in_table(table, "within", "level")
    assert {key: both for key, both in shown.items() if key in want} == want


def test_at_least_is_reached_in_one_group():
    figure = ts.plot.bars(EVENTS, "term", **SAID, at_least="40%")
    want = counted(WITH, ["term"])
    often = {term for (term, _), (n, whole) in want.items() if n / whole >= 0.4}
    assert 0 < len(often) < 5
    assert drawn(figure, "name") == {k: v for k, v in want.items() if k[0] in often}
    table = study().table(EVENTS).add_count("term", at_least="40%")
    assert drawn(figure, "name") == in_table(table, "level")


FIGURES = ["bars", "dots", "butterfly", "heatmap", "radar", "volcano"]


@pytest.mark.parametrize("name", FIGURES)
def test_top_shows_the_same_events_as_the_table(name):
    people, said = PEOPLE, dict(SAID)
    if name == "butterfly":  # it has two sides
        people = PEOPLE[PEOPLE["arm"] != "High"]
        said |= {"subject_data": people, "levels": {"arm": ARMS[:2]}}
    if name == "volcano":
        said["reference"] = "Placebo"
    events = EVENTS[EVENTS["id"].isin(people["id"])]
    figure = getattr(ts.plot, name)(events, "term", **said, top=3)
    levels = {"arm": [*people["arm"].unique()]}
    whole = ts.subject_data(people, id="id", by="arm", levels=levels)
    table = whole.table(events).add_count("term", top=3)
    often = events.groupby("term")["id"].nunique().nlargest(3, keep="all")
    shown = "row" if name == "heatmap" else "name"
    assert {*figure.numbers[shown]} == {*often.index} == {*table.numbers["level"]}
    if name != "heatmap":  # it gives no N
        assert drawn(figure, "name") == in_table(table, "level")
    assert "term: only the 3 most frequent values are shown." in figure.notes


def test_top_keeps_those_as_frequent_as_the_last_and_none_that_nobody_has():
    people = pd.DataFrame({"id": range(1, 7), "arm": [*"AAABBB"]})
    events = pd.DataFrame(
        {
            "id": [1, 2, 3, 1, 4, 2, 5, 4, 5, 6],
            "term": [*["Rash"] * 3, *["Itch", "Cough"] * 2, None, None, None],
        }
    )
    said = {"id": "id", "by": "arm", "subject_data": people}
    figure = ts.plot.bars(events, "term", **said, top=2)
    assert {*figure.numbers["name"]} == {"Rash", "Itch", "Cough", "Missing"}
    assert "term: values as frequent as the last are shown too." in figure.notes
    listed = {"term": ["Rash", "Itch", "Cough", "Fever", "Chills"]}
    figure = ts.plot.bars(events, "term", **said, top=4, levels=listed)
    assert {*figure.numbers["name"]} == {"Rash", "Itch", "Cough", "Missing"}
    for many in (3, 9):
        everything = ts.plot.bars(events, "term", **said, top=many)
        assert {*everything.numbers["name"]} == {"Rash", "Itch", "Cough", "Missing"}
        assert not any("most frequent" in note for note in everything.notes)


def test_top_is_for_each_class_and_for_each_panel():
    figure = ts.plot.dots(EVENTS, "term", **SAID, row_groups="class", top=1)
    table = study().table(EVENTS).add_count("term", inside="class", top=1)
    often = EVENTS.groupby(["class", "term"])["id"].nunique()
    first = {often[one].idxmax() for one in ("Skin", "Gut", "Lung")}
    assert {*figure.numbers["name"]} - {*CLASSES.values()} == first
    assert {*table.numbers["level"]} - {*CLASSES.values()} == first
    assert "term: only the most frequent one is shown in each class." in figure.notes

    figure = ts.plot.bars(EVENTS, "term", **SAID, panels="visit", top=2)
    for visit, rows in EVENTS.groupby("visit"):
        numbers = figure.numbers[figure.numbers["panel"] == visit]
        want = rows.groupby("term")["id"].nunique().nlargest(2, keep="all")
        assert {*numbers["name"]} == {*want.index}
    said = "term: the 2 most frequent values of each visit are shown in every visit."
    assert said in figure.notes


def test_what_is_frequent_in_one_panel_has_its_percent_in_all():
    people = pd.DataFrame({"id": range(1, 5), "arm": "A"})
    events = pd.DataFrame(
        [
            (1, "Rash", 1), (2, "Rash", 1), (1, "Itch", 1), (1, "Cough", 1),
            (1, "Rash", 2), (1, "Itch", 2), (2, "Itch", 2),
        ],
        columns=["id", "term", "visit"],
    )  # fmt: skip
    said = {"id": "id", "by": "arm", "subject_data": people, "panels": "visit"}
    figure = ts.plot.heatmap(events, "term", **said, top=1)
    # Two are shown in each, so the note cannot say that only one is.
    note = "term: the most frequent one of each visit is shown in every visit."
    assert note in figure.notes
    grid = figure.numbers
    found = {(x.panel, x.row): x.value for x in grid.itertuples()}
    assert found == {
        ("1", "Rash"): 50, ("1", "Itch"): 25, ("2", "Rash"): 25, ("2", "Itch"): 50,
    }  # fmt: skip


@pytest.mark.parametrize("wrong", [0, -1, "5%", True, 2.5])
def test_top_is_a_number_of_rows(wrong):
    with pytest.raises(InputError, match=r"bars\(\): top= is how many .* top=5, or at"):
        ts.plot.bars(EVENTS, "term", **SAID, top=wrong)


def test_top_and_at_least_work_together():
    """A figure shows what the table shows with the same two limits."""
    figure = ts.plot.bars(EVENTS, "term", **SAID, top=3, at_least="50%")
    table = study().table(EVENTS).add_count("term", top=3, at_least="50%")
    alone = ts.plot.bars(EVENTS, "term", **SAID, top=3)
    assert {*figure.numbers["name"]} == {*table.numbers["level"]}
    assert 0 < len({*figure.numbers["name"]}) < len({*alone.numbers["name"]})


def test_a_radar_plot_says_that_top_left_too_few():
    with pytest.raises(InputError, match="because of top=2"):
        ts.plot.radar(EVENTS, "term", **SAID, top=2)


def test_top_leaves_no_part_of_a_whole_bar_out():
    with pytest.raises(InputError, match="top=: with stack=True all parts must be"):
        ts.plot.bars(PEOPLE, "sex", by="arm", id="id", stack=True, top=1)


def test_a_class_without_a_frequent_event_has_no_heading():
    """Most subjects have an event of the class Gut, but no event of it is frequent."""
    limit = 0.57
    terms = counted(WITH, ["class", "term"]).items()
    often = {key[:2] for key, (n, whole) in terms if n / whole >= limit}
    classes = counted(WITH, ["class"]).items()
    assert often == {("Skin", "Rash")}
    assert {key[0] for key, (n, whole) in classes if n / whole >= limit} == {
        "Skin",
        "Gut",
    }
    figure = ts.plot.dots(EVENTS, "term", **SAID, row_groups="class", at_least="57%")
    assert figure._spec.panels[0].columns[0].texts == ["Skin", "Rash"]
    table = study().table(EVENTS).add_count("term", inside="class", at_least="57%")
    assert {*table.numbers["level"]} == {"Skin", "Rash"}


def test_lines_with_the_same_count_stand_from_a_to_z():
    people = pd.DataFrame({"id": [1, 2, 3], "arm": ["A", "A", "B"]})
    events = pd.DataFrame({"id": [3, 1, 2], "term": ["Rash", "Cough", "Itch"]})
    figure = ts.plot.bars(events, "term", id="id", by="arm", subject_data=people)
    assert order(figure.numbers["name"]) == ["Cough", "Itch", "Rash"]


def test_sort_by_subjects_by_events_and_by_a_group():
    subjects = WITH.groupby("term")["id"].nunique()
    low = WITH[WITH["arm"] == "Low"].groupby("term")["id"].nunique()
    for sort, size in {
        "frequency": subjects,
        "events": WITH["term"].value_counts(),
        "Low": low,
    }.items():
        for up in (False, True):
            figure = ts.plot.bars(EVENTS, "term", **SAID, **ordered(sort), ascending=up)
            names = order(figure.numbers["name"])
            want = sorted(names, key=lambda x: (size[x] * (1 if up else -1), x))
            assert names == want, (sort, up)


def test_at_risk_leaves_out_who_cannot_have_it():
    with pytest.warns(UserWarning, match="Rash.*not counted") as said:
        figure = ts.plot.bars(EVENTS, "term", **SAID, at_risk={"Rash": {"sex": "F"}})
        table = study().table(EVENTS)
        table = table.add_count("term", at_risk={"Rash": {"sex": "F"}})
        shown = in_table(table, "level")
    women = WITH[WITH["sex"] == "F"]
    want = counted(WITH, ["term"]) | counted(
        women[women["term"] == "Rash"],
        ["term"],
        PEOPLE.loc[PEOPLE["sex"] == "F", "arm"].value_counts(),
    )
    assert drawn(figure, "name") == want == shown
    men = WITH[(WITH["sex"] == "M") & (WITH["term"] == "Rash")]["id"].nunique()
    assert f"{men} subjects in the row 'Rash'" in str(said[0].message)
    assert "Rash: percentages are based only on subjects with sex = F." in figure.notes


def test_an_event_that_nobody_at_risk_has_keeps_its_line():
    rules = {"Cough": {"sex": "none of them"}}
    people = PEOPLE.assign(sex=PEOPLE["sex"].mask(PEOPLE.index > 40, "none of them"))
    with pytest.warns(UserWarning, match="Cough"):
        figure = ts.plot.bars(
            EVENTS, "term", **{**SAID, "subject_data": people}, at_risk=rules
        )
    found = drawn(figure, "name")
    assert [found["Cough", arm][0] for arm in ARMS] == [0, 0, 0]


def test_percent_of_any_event_and_of_a_column():
    """The ten subjects without an event do not count then."""
    figure = ts.plot.bars(EVENTS, "term", **SAID, denominator="with_record")
    active = WITH.drop_duplicates("id")["arm"].value_counts()
    assert drawn(figure, "name") == counted(WITH, ["term"], active)
    assert active.sum() < len(PEOPLE)
    figure = ts.plot.bars(
        EVENTS, "term", **SAID, panels="visit", denominator_by="visit"
    )
    for visit in ("Week 2", "Week 4"):
        rows = WITH[WITH["visit"] == visit]
        want = counted(
            rows, ["visit", "term"], rows.drop_duplicates("id")["arm"].value_counts()
        )
        found = drawn(figure, "panel", "name")
        assert {key: found[key] for key in want} == want
        # Nobody has a cough in Week 2: 0 of as many as in the other lines
        assert all(
            found[visit, "Cough", arm][1] == found[visit, "Rash", arm][1]
            for arm in ARMS
        )


def test_empty_values_have_a_line_of_their_own():
    rows = GAPS.fillna({"term": "Missing"}).merge(PEOPLE, on="id")
    figure = ts.plot.bars(GAPS, "term", **SAID)
    assert drawn(figure, "name") == counted(rows, ["term"])
    assert order(figure.numbers["name"])[-1] == "Missing"


@pytest.mark.parametrize("name", ["bars", "radar"])
def test_the_column_itself_is_no_100_percent(name):
    """Each percent would be 100, so it stops as in a table."""
    with pytest.raises(InputError, match="term is what the figure counts"):
        getattr(ts.plot, name)(GAPS, "term", **SAID, denominator_by="term")
    with pytest.raises(InputError, match="denominator_by=: term is the row itself"):
        str(study().table(GAPS).add_count("term", denominator_by="term"))


def test_a_variable_of_the_subjects_has_all_of_them_as_100_percent():
    """The women with an event, of all women."""
    sex = pd.Series(["F", "M"] * len(PEOPLE)).iloc[: len(PEOPLE)].to_numpy()
    people = PEOPLE.assign(sex=sex)
    rows = EVENTS.merge(people[["id", "sex"]], on="id")
    words = {"id": "id", "denominator_by": "sex"}
    found = ts.plot.bars(rows, "sex", subject_data=people, **words).numbers
    found = found.set_index("name")
    for one in ("F", "M"):
        assert found.loc[one, "n"] == rows.loc[rows["sex"] == one, "id"].nunique()
        assert found.loc[one, "N"] == (sex == one).sum() > found.loc[one, "n"]
    with pytest.raises(InputError, match="sex is what the figure counts"):
        ts.plot.bars(people, "sex", **words)


def test_empty_values_stand_where_levels_says():
    levels = {"arm": ARMS, "term": ["Rash", None, "Pain"]}
    figure = ts.plot.bars(GAPS, "term", **{**SAID, "levels": levels})
    assert order(figure.numbers["name"]) == ["Rash", "Missing", "Pain"]
    table = study().table(GAPS, levels={"term": levels["term"]}).add_count("term")
    assert drawn(figure, "name") == in_table(table, "level")


def test_empty_values_beside_a_value_with_the_name_missing():
    data = GAPS.replace({"term": {"Pain": "Missing"}})
    figure = ts.plot.bars(data, "term", **SAID)
    rows = GAPS.fillna({"term": "Missing value"}).replace({"term": {"Pain": "Missing"}})
    assert drawn(figure, "name") == counted(rows.merge(PEOPLE, on="id"), ["term"])


def test_levels_that_overlap_and_a_level_without_rows():
    levels = {"Any skin": ["Rash", "Itch"], "Rash": "Rash", "Never seen": "Gout"}
    figure = ts.plot.bars(
        EVENTS, "term", **{**SAID, "levels": {"arm": ARMS, "term": levels}}
    )
    skin = WITH[WITH["term"].isin(["Rash", "Itch"])].assign(term="Any skin")
    want = counted(pd.concat([skin, WITH[WITH["term"] == "Rash"]]), ["term"])
    want |= {("Never seen", arm): (0, int(SIZES[arm])) for arm in ARMS}
    assert drawn(figure, "name") == want


def test_two_columns_of_groups_and_a_total():
    """Each pair of values is a group, and the total counts each subject once."""
    figure = ts.plot.dots(
        EVENTS, "term", id="id", by=["sex", "arm"], subject_data=PEOPLE
    )
    people = PEOPLE.assign(arm=PEOPLE["sex"] + ", " + PEOPLE["arm"])
    rows = EVENTS.merge(people, on="id")
    n = rows.groupby(["term", "arm"])["id"].nunique()
    found = drawn(figure, "name")
    both = {
        key: (int(n.get(key, 0)), int((people["arm"] == key[1]).sum())) for key in found
    }
    assert found == both
    assert {arm for _, arm in found} == {*people["arm"]}
    total = drawn(ts.plot.bars(EVENTS, "term", **SAID, total=True), "name")
    everybody = WITH.groupby("term")["id"].nunique()
    assert {k[0]: v for k, v in total.items() if k[1] == "Total"} == {
        term: (n, 45) for term, n in everybody.items()
    }


@pytest.mark.parametrize("more", [{}, {"stack": "severity"}])
def test_polars_and_categories_change_nothing(more):
    usual = ts.plot.bars(EVENTS, "term", **SAID, **more)
    rising = pd.CategoricalDtype(SEVERITY, ordered=True)
    kinds = EVENTS.astype({"term": "category", "severity": rising})
    people = pl.from_pandas(PEOPLE)
    names = ("name", "part") if more else ("name",)
    for data, subject_data in ((pl.from_pandas(EVENTS), people), (kinds, PEOPLE)):
        figure = ts.plot.bars(
            data, "term", **{**SAID, "subject_data": subject_data}, **more
        )
        assert drawn(figure, *names) == drawn(usual, *names)


def test_the_order_of_the_rows_changes_nothing():
    mixed = EVENTS.sample(frac=1, random_state=3)
    for more in ({}, {"stack": "severity"}, {"panels": "visit"}):
        one, two = (ts.plot.bars(x, "term", **SAID, **more) for x in (EVENTS, mixed))
        pd.testing.assert_frame_equal(one.numbers, two.numbers)
        assert one.notes == two.notes


def test_stack_says_which_word_is_wrong():
    for name in ("bars", "butterfly"):
        two = {**SAID, "levels": {"arm": ["Placebo", "High"]}}
        with pytest.raises(
            InputError, match=r"^stack=: the order of visit is not known"
        ):
            getattr(ts.plot, name)(EVENTS, "term", **two, stack="visit")


def test_a_subject_with_a_missing_value_is_not_at_risk_with_a_word() -> None:
    people = pd.DataFrame({"id": [1, 2, 3], "arm": "A", "sex": ["M", "F", None]})
    events = pd.DataFrame({"id": [1, 2], "term": ["Prostatitis", "Rash"]})
    study = ts.subject_data(people, id="id", by="arm", labels={"sex": "Sex"})
    with pytest.warns(UserWarning, match="Sex: 1 subject with a missing value counts"):
        plot = study.plot.dots(events, "term", at_risk={"Prostatitis": {"sex": "M"}})
        assert len(plot.results)
