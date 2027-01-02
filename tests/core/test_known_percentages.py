"""What 100 % is and how rows are sorted, against answers from R and by hand.

``known/percentages.R`` works them out from the sentences of the guide. The package
takes no part in it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from table_data import labels, only_page, row, stops

import tabsummary as ts

KNOWN = Path(__file__).parent / "known"
PEOPLE = pd.read_csv(KNOWN / "people.csv")
RECORDS = pd.read_csv(KNOWN / "records.csv")
ANSWERS = pd.read_csv(KNOWN / "percentages.csv", keep_default_na=False)
ORDERS = pd.read_csv(KNOWN / "orders.csv")
WORDS = ["column_n", "with_record", "with_value", "row_total"]
PARTS = {
    "plain": [],
    "visit": ["visit"],
    "sex": ["sex"],
    "sex and visit": ["sex", "visit"],
}


def study() -> Any:
    return ts.subject_data(
        PEOPLE, id="id", by="arm", levels={"value": ["Low", "Normal", "High"]}
    )


def counted(table: Any) -> dict[tuple[str, str, str], tuple[int, int]]:
    """By part, row and column: n and N."""
    found = table.numbers
    found = found[found["statistic"].isin(["n", "N"]) & (found["level"] != "Missing")]
    out: dict[Any, dict[str, int]] = {}
    for one in found.itertuples():
        part = " ".join(
            x.split(" = ")[1] for x in str(one.within or "").split(", ") if x
        )
        column = one.group.replace(" | ", " ")
        out.setdefault((part, one.level, column), {})[one.statistic] = int(one.value)
    return {key: (pair["n"], pair["N"]) for key, pair in out.items()}


def answers(case: str, word: str) -> dict[tuple[str, str, str], tuple[int, int]]:
    own = ANSWERS[(ANSWERS["case"] == case) & (ANSWERS["word"] == word)]
    assert len(own)
    return {(x.part, x.row, x.column): (x.n, x.N) for x in own.itertuples()}


@pytest.mark.parametrize("case", PARTS)
@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("place", ["table", "step"])
def test_each_word_in_each_part_of_a_table(case: str, word: str, place: str) -> None:
    said = {"denominator": word}
    table = study().table(
        RECORDS, row_groups=PARTS[case], total=True, **said if place == "table" else {}
    )
    table = table.add_count(
        "value", stats="n/N (%)", **said if place == "step" else {}
    )
    assert counted(table) == answers(case, word)


def test_without_a_word_it_is_n_of_the_column() -> None:
    table = study().table(RECORDS, total=True).add_count("value", stats="n/N (%)")
    assert counted(table) == answers("plain", "column_n")


@pytest.mark.parametrize("place", ["table", "step"])
def test_the_persons_with_the_same_value_of_a_variable(place: str) -> None:
    said = {"denominator_by": "base"}
    table = study().table(
        RECORDS, row_groups="visit", columns=["arm", "base"],
        **said if place == "table" else {},
    )  # fmt: skip
    table = table.add_count("value", stats="n/N (%)", **said if place == "step" else {})
    assert counted(table) == answers("base", "by:base")


# ---- by hand: 5 persons in A, 6 in B

SMALL = pd.DataFrame({"id": range(1, 12), "arm": ["A"] * 5 + ["B"] * 6})
GRADES = pd.DataFrame(
    {
        # 1 comes twice, 4 has a record without a value, 5 and 11 have no record
        "id": [1, 1, 2, 3, 4, 6, 7, 8, 9, 10],
        "grade": ["High"] * 3 + ["Low", None] + ["High"] * 4 + ["Low"],
    }
)


@pytest.mark.parametrize(
    "word, a, b",
    [
        ("column_n", "2/5 (40.0)", "4/6 (66.7)"),
        ("with_record", "2/4 (50.0)", "4/5 (80.0)"),
        ("with_value", "2/3 (66.7)", "4/5 (80.0)"),
        ("row_total", "2/6 (33.3)", "4/6 (66.7)"),
    ],
)
def test_the_example_of_the_guide(word: str, a: str, b: str) -> None:
    study = ts.subject_data(SMALL, id="id", by="arm")
    table = study.table(GRADES, denominator=word).add_count("grade", stats="n/N (%)")
    assert row(only_page(table), "High") == [a, b]


# ---- the order of the rows


def order(**words: Any) -> list[str]:
    return labels(only_page(study().table(RECORDS).add_count("term", **words)))


@pytest.mark.parametrize("word", ORDERS["word"].unique())
def test_the_order_of_the_rows(word: str) -> None:
    said = {"sort_by": word[3:]} if word.startswith("by:") else {"sort": word}
    want = [*ORDERS[ORDERS["word"] == word]["term"]]
    found = order(**said)
    assert [x for x in found if x in want] == want
    assert len(want) == 5


def test_a_total_column_does_not_change_the_order() -> None:
    table = study().table(RECORDS, total=True).add_count("term", sort="frequency")
    want = [*ORDERS[ORDERS["word"] == "frequency"]["term"]]
    assert [x for x in labels(only_page(table)) if x in want] == want


# ---- what stops


def test_a_word_and_a_name_together_stop() -> None:
    table = study().table(RECORDS)
    both = ["denominator=", "denominator_by=", "only one"]
    stops(
        lambda: table.add_count("value", denominator="column_n", denominator_by="arm"),
        *both,
    )
    stops(
        lambda: study().table(RECORDS, denominator="column_n", denominator_by="arm"),
        *both,
    )
    both = ["sort=", "sort_by=", "only one"]
    stops(lambda: table.add_count("term", sort="events", sort_by="A"), *both)


@pytest.mark.parametrize(
    "said, right",
    [
        ({"denominator": "base"}, 'denominator_by="base"'),
        ({"denominator_by": "row_total"}, 'denominator="row_total"'),
        ({"denominator": "row"}, 'denominator="row_total"'),
        ({"denominator": "column"}, 'denominator="column_n"'),
        ({"denominator": "N"}, 'denominator="column_n"'),
        ({"denominator": "non-missing"}, 'denominator="with_value"'),
        ({"denominator": "with_recrd"}, 'denominator="with_record"'),
        ({"denominator": 40}, '"column_n", "with_value", "with_record", "row_total"'),
        ({"sort": "A"}, 'sort_by="A"'),
        ({"sort_by": "frequency"}, 'sort="frequency"'),
        ({"sort": "alphabet"}, 'sort="alphabetical"'),
        ({"sort": "frequncy"}, 'sort="frequency"'),
        ({"sort": True}, '"frequency", "events", "alphabetical"'),
    ],
)
def test_the_message_shows_what_to_write(said: dict[str, Any], right: str) -> None:
    stops(
        lambda: study().table(RECORDS).add_count("term", **said),
        right.replace("(", r"\("),
    )


def test_a_variable_or_a_treatment_with_the_name_of_a_word() -> None:
    people = PEOPLE.assign(arm=PEOPLE["arm"].replace({"B": "frequency"}))
    records = RECORDS.rename(columns={"base": "row_total"})
    both = ts.subject_data(
        people, id="id", by="arm", levels={"value": ["Low", "Normal", "High"]}
    )
    table = both.table(records, row_groups="visit", columns=["arm", "row_total"])
    table = table.add_count("value", stats="n/N (%)", denominator_by="row_total")
    found = {
        (a, b, c.replace("frequency", "B")): x
        for (a, b, c), x in counted(table).items()
    }
    assert found == answers("base", "by:base")
    table = both.table(records).add_count("term", sort_by="frequency")
    want = [*ORDERS[ORDERS["word"] == "by:B"]["term"]]
    assert [x for x in labels(only_page(table)) if x in want] == want
