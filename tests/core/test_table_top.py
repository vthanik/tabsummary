"""``add_count(top=)``: only the most frequent values.

Twelve people, counted by hand. Town: Ulm 4, Bonn 3, Kiel 2, Trier 2, Mainz 1, and one
person gives none. Of arm A: Ulm 1, Bonn 3, Kiel 1, Trier 0, Mainz 1.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from scipy.stats import chi2_contingency
from table_data import labels, only_page, row, stops

import tabsummary as ts

TOWNS = ["Ulm", *["Bonn"] * 3, "Kiel", "Mainz", *["Ulm"] * 3, "Kiel", *["Trier"] * 2]
PEOPLE = pd.DataFrame(
    {"id": range(13), "arm": [*"AAAAAABBBBBB", "B"], "town": [*TOWNS, None]}
)
EVENTS = pd.DataFrame(
    [
        (i, kind, term)
        for kind, terms in {
            "Head": {"Ache": 4, "Buzz": 2, "Cold": 1},
            "Skin": {"Rash": 3, "Scar": 3, "Tan": 1},
        }.items()
        for term, n in terms.items()
        for i in range(n)
    ],
    columns=["id", "kind", "term"],
)


def table(**words: Any) -> Any:
    return ts.table(PEOPLE, id="id", **{"columns": "arm", **words})


def notes(made: Any) -> str:
    return "\n".join(only_page(made).notes)


def test_the_most_frequent_values_over_all_treatments() -> None:
    page = only_page(table().add_count("town", top=2))
    assert labels(page)[-3:] == ["Bonn", "Ulm", "Missing"]
    # Kiel is as frequent as Bonn in neither arm, and 100% is still N.
    assert row(page, "Bonn") == ["3 (50.0)", "0"]
    assert row(page, "Ulm") == ["1 (16.7)", "3 (42.9)"]
    assert notes(table().add_count("town", top=2)) == (
        "town: only the 2 most frequent values are shown."
    )


def test_ties_at_the_end_are_all_kept() -> None:
    made = table().add_count("town", top=3, sort="frequency")
    assert labels(only_page(made))[-5:] == ["Ulm", "Bonn", "Kiel", "Trier", "Missing"]
    assert "values as frequent as the last are shown too" in notes(made)


@pytest.mark.parametrize("top", [5, 99])
def test_nothing_is_said_if_nothing_is_hidden(top: int) -> None:
    assert str(table().add_count("town", top=top)) == str(table().add_count("town"))


def test_a_value_that_nobody_has_is_not_among_the_most_frequent() -> None:
    levels = {"town": ["Ulm", "Bonn", "Kiel", "Trier", "Mainz", "Rom", "Oslo"]}
    made = table(levels=levels).add_count("town", top=6)
    assert labels(only_page(made))[-6:] == [*levels["town"][:5], "Missing"]


def test_a_total_counts_nobody_twice() -> None:
    made = table(total=True).add_count("town", top=2)
    assert row(only_page(made), "Ulm")[-1] == "4 (30.8)"
    assert "Kiel" not in labels(only_page(made))


def test_inside_a_class_the_most_frequent_ones_of_each() -> None:
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    made = study.table(EVENTS).add_count("term", inside="kind", top=1)
    page = only_page(made)
    assert [x for x in labels(page) if x not in ("term", "kind / term")][-5:] == [
        "Head", "Ache", "Skin", "Rash", "Scar",
    ]  # fmt: skip
    assert row(page, "Head") == ["4 (66.7)", "0"]  # the class counts all its terms
    assert "term: only the most frequent one is shown in each kind." in notes(made)


def test_the_p_value_looks_at_all_values() -> None:
    known = PEOPLE.dropna()
    expected = chi2_contingency(pd.crosstab(known["town"], known["arm"]).to_numpy())[1]
    for top in (1, 2):
        made = table().add_count("town", top=top).add_comparison("p-value")
        found = made.numbers.set_index("statistic")["value"]
        assert found["p"] == pytest.approx(expected)
        assert "The p-value of town uses all its values." in notes(made)
    assert "all its values" not in notes(
        table().add_count("town", top=9).add_comparison("p-value")
    )


def test_each_section_has_its_own() -> None:
    made = ts.table(PEOPLE, id="id", row_groups="arm").add_count("town", top=1)
    found = labels(only_page(made))
    assert "Bonn" in found
    assert "Ulm" in found
    assert "Kiel" not in found


@pytest.mark.parametrize("top", [0, -1, 2.5, "5%", True])
def test_top_is_a_number_of_values(top: Any) -> None:
    stops(
        lambda: table().add_count("town", top=top), "how many values", 'at_least="5%"'
    )


def test_errors() -> None:
    stops(lambda: table().add_count(rows="Any", top=3), "name one")
    stops(lambda: table().add_count(rows={"Any": {}}, top=3), "top=")
    stops(
        lambda: table().add_count("town", stats=["n", "cumulative n"], top=3),
        "needs all rows, and top= leaves",
    )
