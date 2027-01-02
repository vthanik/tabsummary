"""``top=``, ``sort=`` and ``at_least=`` for the rows that the user writes."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops

import tabsummary as ts

RNG = np.random.default_rng(7)
SHARES = {"D1": 0.5, "D2": 0.1, "D3": 0.3, "D4": 0.02, "D5": 0.4, "D6": 0.3, "D7": 0}
PEOPLE = pd.DataFrame(
    {
        "id": range(120),
        "arm": RNG.choice(["A", "B", "C"], 120, p=[0.5, 0.3, 0.2]),
        "sex": RNG.choice(["F", "M"], 120),
        "days": 100,
        **{k: np.where(RNG.random(120) < p, "Y", "N") for k, p in SHARES.items()},
    }
)
NAMES = [*SHARES]
LONG = {name: {name: "Y"} for name in NAMES if name != "D7"}
"""Nobody has D7. A list knows what yes is, and a dictionary would stop."""


def table(**words: Any) -> Any:
    return ts.table(PEOPLE, id="id", columns="arm", **words)


def printed(made: Any) -> list[str]:
    return [label for label, _ in only_page(made).rows]


def notes(made: Any) -> list[str]:
    return [str(one) for one in only_page(made).notes]


def cells(made: Any) -> dict[str, list[str]]:
    return dict(only_page(made).rows)


def often(who: pd.DataFrame = PEOPLE) -> pd.Series:
    """Subjects with each disease, counted in pandas."""
    return (who[NAMES] == "Y").sum()


def by_frequency(count: pd.Series) -> list[str]:
    """The most frequent first. Equal ones keep their order."""
    return [*count.sort_values(ascending=False, kind="stable").index]


@pytest.mark.parametrize("rows", [[*LONG], LONG], ids=["list", "dictionary"])
def test_sort(rows: Any) -> None:
    made = table().add_count(rows=rows, sort=ts.FREQUENCY)
    assert printed(made) == by_frequency(often()[[*LONG]])
    in_b = table(total=True).add_count(rows=rows, sort="B")
    assert printed(in_b) == by_frequency(often(PEOPLE[PEOPLE.arm == "B"])[[*LONG]])


def test_top_keeps_the_order_and_names_it() -> None:
    first = by_frequency(often())[:3]
    made = table().add_count(rows=NAMES, top=3)
    assert printed(made) == [name for name in NAMES if name in first]
    assert notes(made) == ["Only the 3 most frequent rows are shown."]
    both = table().add_count(rows=NAMES, top=3, sort=ts.FREQUENCY, label="Diseases")
    assert printed(both) == ["Diseases", *first]
    assert notes(both) == ["Diseases: only the 3 most frequent rows are shown."]
    one = table().add_count(rows=NAMES, top=1)
    assert notes(one) == ["Only the most frequent row is shown."]


def test_the_numbers_of_a_row_stay() -> None:
    every = cells(table(total=True).add_count(rows=NAMES))
    some = cells(table(total=True).add_count(rows=NAMES, top=4, at_least="5%"))
    assert some == {name: every[name] for name in some}


def test_top_with_equal_rows() -> None:
    small = pd.DataFrame({"a": ["Y", "Y", "N"], "b": ["Y", "N", "N"],
                          "c": ["N", "N", "Y"], "d": ["N"] * 3})  # fmt: skip
    made = ts.table(small, id=ts.ROW).add_count(rows=["a", "b", "c", "d"], top=2)
    assert printed(made) == ["a", "b", "c"]
    assert notes(made) == [
        "Only the 2 most frequent rows are shown.",
        "Rows as frequent as the last are shown too.",
    ]


def test_at_least() -> None:
    share = (PEOPLE[NAMES] == "Y").groupby(PEOPLE.arm).mean()
    count = (PEOPLE[NAMES] == "Y").groupby(PEOPLE.arm).sum()
    made = table(total=True).add_count(rows=NAMES, at_least="30%")
    assert printed(made) == [n for n in NAMES if (share[n] >= 0.3).any()]
    assert notes(made) == ["Rows with at least 30% in any group are shown."]
    ten = table().add_count(rows=NAMES, at_least=10, label="Diseases")
    assert printed(ten)[1:] == [n for n in NAMES if (count[n] >= 10).any()]
    assert notes(ten) == [
        "Diseases: rows with at least 10 subjects in any group are shown."
    ]
    by_rule = table().add_count(
        rows=NAMES, at_least=lambda row: row.label == "D4" or row.n["A"] > 20
    )
    assert printed(by_rule) == [n for n in NAMES if n == "D4" or count[n]["A"] > 20]
    assert notes(by_rule) == ["Only some of the rows are shown."]


def test_a_row_without_a_condition_always_prints_in_its_place() -> None:
    rows = {"Everybody": {}, **LONG, "Again": {}}
    made = table().add_count(rows=rows, top=2, sort=ts.FREQUENCY, at_least="20%")
    first = by_frequency(often())[:2]
    assert printed(made) == ["Everybody", *first, "Again"]


def test_a_row_that_does_not_print_leaves_no_note() -> None:
    gaps = PEOPLE.assign(D4=PEOPLE.D4.where(PEOPLE.id > 2))
    made = ts.table(gaps, id="id", columns="arm").add_count(rows=NAMES, top=2)
    assert not [one for one in notes(made) if "D4" in one]
    shown = ts.table(gaps, id="id", columns="arm").add_count(rows=NAMES)
    assert "D4 (3 subjects)" in notes(shown)[0]


def test_nothing_is_left() -> None:
    made = table().add_count("sex").add_count(rows=NAMES, at_least="99%", label="Ill")
    assert "Ill" not in printed(made) and "D1" not in printed(made)


def test_each_page_has_its_own_choice() -> None:
    made = ts.table(PEOPLE, id="id", columns="arm", pages="sex").add_count(
        rows=NAMES, top=2, sort=ts.FREQUENCY
    )
    for page, sex in zip(made.pages, ["F", "M"], strict=True):
        found = [label for label, _ in page.rows]
        assert found[:2] == by_frequency(often(PEOPLE[PEOPLE.sex == sex]))[:2]


def test_rates() -> None:
    at = {"count": "subjects", "time": "days", "time_unit": "days"}
    made = table().add_rate(rows=LONG, at_least="30%", sort=ts.FREQUENCY, **at)
    share = (PEOPLE[NAMES] == "Y").groupby(PEOPLE.arm).mean()
    assert printed(made) == [
        n for n in by_frequency(often()) if (share[n] >= 0.3).any()
    ]


def test_comparisons_stand_beside_the_right_rows() -> None:
    def made(**words: Any) -> dict[str, list[str]]:
        step = table().add_count(rows=NAMES[:6], **words)
        return cells(step.add_comparison("p-value"))

    every, some = made(), made(sort=ts.FREQUENCY, top=3)
    assert list(some) != list(every)
    assert some == {name: every[name] for name in some}


def test_other_rows_of_the_table_keep_their_place() -> None:
    made = (
        table()
        .add_count("sex")
        .add_count(rows=NAMES, top=2, sort=ts.FREQUENCY, label="Diseases")
        .add_count(rows="Everybody")
    )
    first = by_frequency(often())[:2]
    assert printed(made) == ["sex", "F", "M", "Diseases", *first, "Everybody"]


def test_one_text_has_nothing_to_choose() -> None:
    for words in ({"at_least": 5}, {"sort": ts.FREQUENCY}, {"top": 3}):
        for rows in ("All", {"All": {}}):
            stops(lambda r=rows, w=words: table().add_count(rows=r, **w), "name one")
    stops(lambda: table().add_count(rows=NAMES, top="5%"), re.escape("top=5"))
    stops(lambda: table().add_count(rows=NAMES, sort="Z"), "column label, not 'Z'")
