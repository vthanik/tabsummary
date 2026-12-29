"""Circles of two or three sets: every number against a count in pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.patches import Circle
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.venn import venn

RNG = np.random.default_rng(5)
EFFECTS = pd.DataFrame(
    {"id": RNG.integers(0, 80, 160), "what": RNG.choice(["Rash", "Cough", "Pain"], 160)}
)
PEOPLE = pd.DataFrame({"id": range(100), "arm": RNG.choice(["Drug", "Placebo"], 100)})
ORDER = {"what": ["Rash", "Cough", "Pain"]}


def draw(sets: Any = "what", data: Any = EFFECTS, **more: Any) -> Any:
    return venn(data, sets, **{"id": "id", "levels": ORDER, **more})


def ids(what: str) -> set[int]:
    return set(EFFECTS.loc[EFFECTS["what"] == what, "id"])


def test_each_number_stands_where_it_belongs() -> None:
    ax = draw(out_of=PEOPLE).axes
    circles = [p for p in ax.patches if isinstance(p, Circle)]
    outlines = [p for p in circles if p.get_facecolor()[3] == 0]
    assert len(outlines) == 3
    sets = [ids(w) for w in ORDER["what"]]
    everybody = set(PEOPLE["id"])
    seen = 0
    for text in ax.texts:
        if not text.get_text().isdigit():
            continue
        x, y = text.get_position()
        inside = [
            np.hypot(x - c.center[0], y - c.center[1]) < c.radius for c in outlines
        ]
        assert any(inside)
        want = everybody
        for one, yes in zip(sets, inside, strict=True):
            want = want & one if yes else want - one
        assert int(text.get_text()) == len(want)
        seen += 1
    assert seen == 7
    nobody = len(everybody - set.union(*sets))
    assert nobody and f"None of them: {nobody}" in words(ax.figure)
    assert f"n = {len(sets[0])}" in words(ax.figure)


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_group_has_its_own_circles(engine: str) -> None:
    turn = pl.from_pandas if engine == "polars" else (lambda x: x)
    plot = draw(data=turn(EFFECTS), out_of=turn(PEOPLE), by="arm")
    rows = plot.frame if engine == "pandas" else plot.frame.to_pandas()
    assert dict(rows.groupby("group")["subjects"].sum()) == dict(
        PEOPLE["arm"].value_counts()
    )
    drug = set(PEOPLE.loc[PEOPLE["arm"] == "Drug", "id"])
    row = rows[(rows["group"] == "Drug") & (rows["sets"] == "Only Rash and Pain")]
    want = len((ids("Rash") & ids("Pain") & drug) - ids("Cough"))
    assert list(row["subjects"]) == [want]
    assert list(row["percent"]) == [pytest.approx(100 * want / len(drug))]
    # The sizes of the sets, group by group, in the order in which they are read.
    texts = [t.get_text() for t in plot.axes.texts]
    sizes = [t for t in texts if t.startswith("n = ")]
    groups = [drug, set(PEOPLE["id"]) - drug]
    assert sizes == [f"n = {len(ids(w) & g)}" for g in groups for w in ORDER["what"]]
    heads = [t for t in texts if "(N" in t]
    assert heads == [f"Drug (N = {len(drug)})", f"Placebo (N = {100 - len(drug)})"]
    subjects = ts.subject_data(turn(PEOPLE), id="id", by="arm")
    again = subjects.plot.venn(turn(EFFECTS), "what", levels=ORDER)
    assert again.alt == plot.alt


def test_other_ways_to_write_sets() -> None:
    sets = {
        "Rash": {"what": "Rash"},
        "Low number": {"data": PEOPLE, "where": {"id": "<30"}},
    }
    rows = draw(sets, out_of=PEOPLE).frame
    rash, low = ids("Rash"), set(range(30))
    both, one, two, none = rows["subjects"]
    assert (both, one, two) == (len(rash & low), len(rash - low), len(low - rash))
    assert none == 100 - len(rash | low)
    flags = pd.DataFrame(
        {"smoker": ["Y", "N", "Y", None], "Diabetes": [True, True, False, False]}
    )
    plot = venn(flags, ["smoker", "Diabetes"], labels={"smoker": "Smoker"})
    assert plot.frame["subjects"].tolist() == [1, 1, 1, 1]
    assert plot.frame["sets"][1] == "Only Smoker"
    assert "Smoker: missing in 1 subject, counted as no." in plot.notes


def test_rows_that_belong_to_no_set_are_counted() -> None:
    data = pd.DataFrame({"id": [1, 1, 2, 3], "what": ["Rash", "Cough", "Pain", None]})
    plot = draw(data=data, levels={"what": ["Rash", "Cough"]})
    assert plot.frame["subjects"].tolist() == [1, 0, 0, 2]
    assert "Not in any set: 1 row with missing what." in plot.notes
    assert "Not in any set: 1 row with another value of what." in plot.notes


@pytest.mark.parametrize("groups", [1, 2, 3, 5, 8])
def test_long_names_and_many_groups_can_be_read(groups: int) -> None:
    data = PEOPLE.assign(arm=[f"Group {i % groups} of the study" for i in range(100)])
    sets = {
        "General disorders and administration site conditions": {"what": "Rash"},
        "Skin and subcutaneous tissue disorders": {"what": "Cough"},
        "Another set with quite a long name that goes on": {"what": "Pain"},
    }
    check_readable(draw(sets, out_of=data, by="arm"))
    two = dict([*sets.items()][:2])
    plot = draw(two, out_of=data, by="arm" if groups > 1 else None)
    check_readable(plot)
    assert not [w for w in words(plot.figure) if w.endswith("-")]


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"sets": None}, "say what the sets are"),
        ({"sets": "waht"}, "Did you mean 'what'"),
        ({"sets": {"A": {"what": "Rash"}}}, "1 set cannot overlap"),
        ({"sets": {"A": "Rash", "B": "Pain"}}, "write a condition"),
        ({"sets": ["id", "what"]}, "yes and no"),
        ({"sets": "arm", "data": PEOPLE, "levels": None}, "only one row"),
        ({"sets": {"A": {"data": PEOPLE, "what": 1}, "B": {}}}, 'belong into "where"'),
        ({"levels": {"what": ["Rash"]}}, "nothing can overlap"),
        ({"colors": {"Rush": "red"}}, "Did you mean 'Rash'"),
        ({"x_axis": {}}, "has no meaning"),
        ({"size": (7, 1.5)}, "needs a height of"),
    ],
)
def test_what_does_not_fit_stops_with_help(more: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**more)
    many = pd.DataFrame({"id": [1, 1, 1, 1], "what": list("abcd")})
    with pytest.raises(InputError, match="upset"):
        venn(many, "what", id="id")
