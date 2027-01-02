"""``groups=["Any dose"]``: a class that holds other ones, against the reference.

The results are those of a table whose data hold the pooled subjects as a group of its
own, and for the model the least squares of numpy.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops
from test_table_model import headings

import tabsummary as ts

rng = np.random.default_rng(7)
N = 30
PEOPLE = pd.DataFrame({
    "id": range(4 * N), "arm": np.repeat(["None", "Low", "Mid", "High"], N),
    "base": rng.normal(50, 10, 4 * N).round(1),
})  # fmt: skip
DOSE = PEOPLE["arm"].map({"None": 0, "Low": 2, "Mid": 4, "High": 6})
PEOPLE["score"] = (PEOPLE["base"] * 0.5 + DOSE + rng.normal(0, 5, 4 * N)).round(1)
PEOPLE["sick"] = np.where(rng.random(4 * N) < 0.2 + DOSE / 15, "Y", "N")
PEOPLE["days"] = rng.exponential(100 + 20 * DOSE).round() + 1
PEOPLE["event"] = (rng.random(4 * N) < 0.7).astype(int)
ALL = ["Low", "Mid", "High"]
LEVELS = {"arm": {"None": "None", "Low": "Low", "High": "High", "Any dose": ALL}}


def joined(**words: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm", levels=LEVELS).table(**words)


def pooled() -> Any:
    """The treated subjects stand in the data a second time, as other subjects."""
    more = PEOPLE[PEOPLE["arm"] != "None"].assign(arm="Any dose")
    more["id"] += 1000
    data = pd.concat([PEOPLE[PEOPLE["arm"] != "Mid"], more])
    order = {"arm": ["None", "Low", "High", "Any dose"]}
    return ts.subject_data(data, id="id", by="arm", levels=order).table()


def filled(table: Any) -> Any:
    return (
        table.add_summary("score", stats=["mean (sd)", "median"])
        .add_count(rows="Sick", where={"sick": "Y"})
        .add_survival(time="days", event={"event": 1}, stats="median", time_unit="days")
    )


@pytest.mark.parametrize("groups", ["Any dose", ["Any dose", "High"]])
def test_the_same_as_a_group_of_its_own(groups: Any) -> None:
    for words in (
        ["difference (ci)", "p-value"], ["odds ratio (ci)", "p-value"],
        ["hazard ratio (ci)"], ["median difference (ci)"],
    ):  # fmt: skip
        one, other = (
            filled(table).add_comparison(*words, reference="None", groups=groups)
            for table in (joined(), pooled())
        )
        ours, theirs = only_page(one), only_page(other)
        assert ours.rows == theirs.rows, words
        assert headings(ours) == headings(theirs)


@pytest.mark.parametrize("where", ["row_groups", "subgroups"])
def test_the_same_with_a_model_and_in_each_part(where: str) -> None:
    """In the pooled data each model holds more groups, so only these two are asked."""
    people = PEOPLE[PEOPLE["arm"].isin(["None", "Low", "High"])]
    levels = {"arm": {"None": "None", "Any dose": ["Low", "High"]}}
    by_hand = people.assign(arm=people["arm"].replace(["Low", "High"], "Any dose"))
    made = []
    for data, own in ((people, levels), (by_hand, {"arm": ["None", "Any dose"]})):
        base = ts.subject_data(
            data.assign(sex=np.where(data["id"] % 2, "F", "M")),
            id="id", by="arm", levels=own if data is by_hand else {
                "arm": {"None": "None", "Low": "Low", **own["arm"]}
            },
        )  # fmt: skip
        words = ["difference (ci)", "p-value"]
        words += ["interaction p-value"] * (where == "subgroups")
        table = base.table(**{where: "sex"}).add_summary("score", stats="mean")
        table = table.add_comparison(
            *words, reference="None", groups="Any dose", covariates="base"
        )
        found = table.numbers
        found = found[(found["group"] == "Any dose") & (found["versus"] != "")]
        made.append(found["value"].tolist())
    assert len(made[0]) >= 8  # two parts, each with a difference, two limits and a p
    assert made[0] == pytest.approx(made[1], nan_ok=True)


def test_the_difference_by_hand() -> None:
    made = joined().add_summary("score", stats="mean")
    found = made.add_comparison(
        "difference (ci)", reference="None", groups="Any dose"
    ).numbers
    found = found[found["statistic"] == "difference"]
    treated = PEOPLE["arm"] != "None"
    want = PEOPLE["score"][treated].mean() - PEOPLE["score"][~treated].mean()
    assert found["value"].item() == pytest.approx(want)
    assert (found["group"].item(), found["versus"].item()) == ("Any dose", "None")


def test_the_model_has_these_two_groups_only() -> None:
    made = joined().add_summary("score", stats="mean").add_comparison(
        "difference (ci)", reference="None", groups=["High", "Any dose"],
        covariates="base"
    )  # fmt: skip
    found = made.numbers
    found = found[found["statistic"] == "difference"].set_index("group")["value"]
    treated = (PEOPLE["arm"] != "None").astype(float)
    x = np.column_stack([np.ones(len(PEOPLE)), treated, PEOPLE["base"]])
    want = np.linalg.lstsq(x, PEOPLE["score"], rcond=None)[0][1]
    assert found["Any dose"] == pytest.approx(want)
    notes = only_page(made).notes
    assert any("None and Any dose in a model of their own" in n for n in notes)


def test_without_its_name_it_is_left_out() -> None:
    """``groups=`` asks for it. By default nobody is compared twice."""
    made = joined().add_summary("score", stats="mean")
    page = only_page(made.add_comparison("difference (ci)", reference="None"))
    found = [" ".join(" ".join(c).split()) for c in page.columns]
    assert [h for h in found if "minus" in h] == [
        "Low minus None (95% CI)", "High minus None (95% CI)"
    ]  # fmt: skip


def test_corrected_for_all_pairs_of_the_row() -> None:
    """Holm: the smallest p-value times 3, the next one times 2."""
    made = joined().add_summary("score", stats="mean")
    said = {"reference": "None", "groups": ["Low", "High", "Any dose"]}
    plain = made.add_comparison("p-value", **said).numbers
    holm = made.add_comparison("p-value", **said, p_adjust="holm").numbers
    p = sorted(plain[plain["statistic"] == "p"]["value"])
    want = np.minimum(np.maximum.accumulate([3 * p[0], 2 * p[1], p[2]]), 1)
    assert sorted(holm[holm["statistic"] == "p"]["value"]) == pytest.approx(want)


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"reference": "Low", "groups": "Any dose"}, ["'Any dose'",
        "subjects of 'Low'"]),
        ({"reference": "Any dose"}, ["reference=", "'Any dose'", "other columns"]),
        ({"groups": ["Any dose", "None"]}, ["'Any dose'", 'reference="']),
        ({"reference": "None", "groups": "Total"}, ["'Total'", "other columns"]),
        ({"reference": "None", "groups": ["Low", "High", "Any dose"],
          "p_adjust": "dunnett"}, ["dunnett", "share subjects"]),
    ],
)  # fmt: skip
def test_what_stops(said: dict[str, Any], words: list[str]) -> None:
    made = joined(total="Total").add_summary("score", stats="mean")
    stops(lambda: made.add_comparison("p-value", **said), *words)


def test_an_adjusted_mean_of_overlapping_groups_stops() -> None:
    made = joined().add_summary("score", stats="mean")
    stops(
        lambda: made.add_comparison(
            "adjusted mean (se)", reference="None", groups="Any dose", covariates="base"
        ),
        "adjusted mean", "'Any dose'",
    )  # fmt: skip


def test_the_reference_in_the_message_is_outside_the_class() -> None:
    """The call that it shows runs, also if the first treatment is in "Any dose"."""
    first = {"Low": "Low", "High": "High", "None": "None", "Any dose": ALL}
    made = ts.table(PEOPLE, id="id", columns="arm", levels={"arm": first})
    made = made.add_summary("score", stats="mean")
    said = {"groups": ["Any dose"]}
    stops(lambda: made.add_comparison("p-value", **said), 'with: reference="None"')
    assert only_page(made.add_comparison("p-value", reference="None", **said)).rows


def test_nobody_is_outside_the_class() -> None:
    levels = {"arm": {"Low": "Low", "High": "High", "Any dose": ALL}}
    made = ts.table(PEOPLE, id="id", columns="arm", levels=levels)
    made = made.add_summary("score", stats="mean")
    stops(lambda: made.add_comparison("p-value", groups=["Any dose", "Low"]),
          "'Any dose'", "no treatment is outside", "Leave it out")  # fmt: skip


def test_two_references_of_which_one_is_in_the_class() -> None:
    """ "Any dose" holds the subjects of Low, so it stands against None only."""
    made = joined().add_summary("score", stats="mean")
    groups = ["Low", "High", "Any dose"]
    both = made.add_comparison(
        "difference (ci)", reference=["None", "Low"], groups=groups
    )
    found = both.numbers
    found = found[found["statistic"] == "difference"]
    pairs = [*zip(found["group"], found["versus"], strict=True)]
    assert pairs == [
        ("Low", "None"), ("High", "None"), ("Any dose", "None"), ("High", "Low")
    ]  # fmt: skip
    mean = PEOPLE.groupby("arm")["score"].mean()
    treated = PEOPLE[PEOPLE["arm"] != "None"]["score"].mean()
    assert [*found["value"]] == pytest.approx([
        mean["Low"] - mean["None"], mean["High"] - mean["None"],
        treated - mean["None"], mean["High"] - mean["Low"],
    ])  # fmt: skip
