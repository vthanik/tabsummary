"""One group of ``levels=`` may contain others, such as "Any dose"."""

import pandas as pd
import pytest
from looking import and_joined

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low", "High"]
PEOPLE = pd.DataFrame(
    {"id": range(30), "arm": ARMS * 10, "age": [40 + 7 * i % 41 for i in range(30)]}
)
ANY = {"arm": and_joined(ARMS, "Any dose", ARMS[1:])}


def test_a_group_that_contains_others_has_all_their_subjects():
    plot = ts.plot.boxplot(PEOPLE, "age", by="arm", levels=ANY)
    n = plot.numbers.set_index("group")["n"]
    assert n.to_dict() == {"Placebo": 10, "Low": 10, "High": 10, "Any dose": 20}
    mean = PEOPLE[PEOPLE["arm"] != "Placebo"]["age"].mean()
    row = plot.numbers.set_index("group").loc["Any dose"]
    assert row["mean"] == pytest.approx(mean)


@pytest.mark.parametrize("name", ["boxplot", "histogram", "waterfall", "scatter"])
def test_groups_that_overlap_only_in_part_stop(name):
    levels = {"arm": {"A": ["Placebo", "Low"], "B": ["Low", "High"]}}
    columns = ["age", "id"] if name == "scatter" else ["age"]
    with pytest.raises(InputError, match="'A' and 'B' of arm both hold Low"):
        getattr(ts.plot, name)(PEOPLE, *columns, id="id", by="arm", levels=levels)


def test_a_figure_with_one_symbol_for_each_subject_shows_its_own_group():
    plot = ts.plot.waterfall(PEOPLE, "age", id="id", by="arm", levels=ANY)
    assert plot._spec.groups == (*ARMS,) and len(plot.numbers) == 30
    alone = {"arm": {"Low": "Low", "Any dose": ["Low", "High"]}}
    with pytest.raises(InputError, match="'Any dose' combines groups that are not in"):
        ts.plot.waterfall(PEOPLE, "age", id="id", by="arm", levels=alone)


@pytest.mark.parametrize("word", ["pool", "combine"])
def test_the_old_word_leads_to_levels(word):
    with pytest.raises(InputError, match=f"{word}= is not known.*levels="):
        ts.plot.boxplot(PEOPLE, "age", by="arm", **{word: {"Any dose": ARMS[1:]}})
