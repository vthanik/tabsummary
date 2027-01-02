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
SAID = {"id": "id", "by": "arm", "out_of": PEOPLE, "levels": {"arm": ARMS}}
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
    both = zip(n["count"].astype(int), n["out_of"].astype(int), strict=True)
    return dict(zip(keys, both, strict=True))


def order(names: Iterable[str]) -> list[str]:
    return [*dict.fromkeys(names)]


def study(**more):
    return ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS}, **more)


@pytest.mark.parametrize("name", ["bars", "radar", "dots", "volcano"])
def test_a_subject_counts_once_for_each_event(name):
    more = {"to": "Placebo"} if name == "volcano" else {}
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
    table = study().table(EVENTS, sections="visit").add_count("term")
    assert seen == in_table(table, "within", "level")


def test_a_class_counts_a_subject_once():
    """Somebody with a rash and an itch is one subject of the class Skin."""
    figure = ts.plot.dots(EVENTS, "term", **SAID, sections="class")
    assert drawn(figure, "section", "name") == counted(WITH, ["class", "term"])
    lines = ts.plot._terms.read_terms("dots", EVENTS, "term", SAID, heading="class")
    found = {
        (line.name, arm): (count.n, count.out_of)
        for line in lines[0].lines
        if line.is_heading
        for arm, count in line.counts.items()
    }
    assert found == counted(WITH, ["class"])
    table = study().table(EVENTS).add_count("term", inside="class")
    shown = {
        key: both for key, both in in_table(table, "within", "level").items() if key[0]
    }
    assert drawn(figure, "section", "name") == shown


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
    figure = ts.plot.dots(EVENTS, "term", **SAID, sections="class", at_least="57%")
    assert figure._spec.panels[0].columns[0].texts == ["Skin", "Rash"]
    table = study().table(EVENTS).add_count("term", inside="class", at_least="57%")
    assert {*table.numbers["level"]} == {"Skin", "Rash"}


def test_lines_with_the_same_count_stand_from_a_to_z():
    people = pd.DataFrame({"id": [1, 2, 3], "arm": ["A", "A", "B"]})
    events = pd.DataFrame({"id": [3, 1, 2], "term": ["Rash", "Cough", "Itch"]})
    figure = ts.plot.bars(events, "term", id="id", by="arm", out_of=people)
    assert order(figure.numbers["name"]) == ["Cough", "Itch", "Rash"]


def test_sort_by_subjects_by_events_and_by_a_group():
    subjects = WITH.groupby("term")["id"].nunique()
    low = WITH[WITH["arm"] == "Low"].groupby("term")["id"].nunique()
    for sort, size in {
        ts.FREQUENCY: subjects,
        ts.EVENTS: WITH["term"].value_counts(),
        "Low": low,
    }.items():
        for up in (False, True):
            figure = ts.plot.bars(EVENTS, "term", **SAID, sort=sort, ascending=up)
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
            EVENTS, "term", **{**SAID, "out_of": people}, at_risk=rules
        )
    found = drawn(figure, "name")
    assert [found["Cough", arm][0] for arm in ARMS] == [0, 0, 0]


def test_percent_of_any_event_and_of_a_column():
    """The ten subjects without an event do not count then."""
    figure = ts.plot.bars(EVENTS, "term", **SAID, percent_of=ts.WITH_RECORD)
    active = WITH.drop_duplicates("id")["arm"].value_counts()
    assert drawn(figure, "name") == counted(WITH, ["term"], active)
    assert active.sum() < len(PEOPLE)
    figure = ts.plot.bars(EVENTS, "term", **SAID, panels="visit", percent_of="visit")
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


def test_percent_of_the_column_itself_also_for_the_empty_values():
    """12 of 0 subjects stood there while this module was written."""
    figure = ts.plot.bars(GAPS, "term", **SAID, percent_of="term")
    assert all(n == whole for n, whole in drawn(figure, "name").values())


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
    figure = ts.plot.dots(EVENTS, "term", id="id", by=["sex", "arm"], out_of=PEOPLE)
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
    for data, out_of in ((pl.from_pandas(EVENTS), people), (kinds, PEOPLE)):
        figure = ts.plot.bars(data, "term", **{**SAID, "out_of": out_of}, **more)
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
