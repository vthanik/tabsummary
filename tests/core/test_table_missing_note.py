"""A value that is missing: the table says so only if somebody asks for it."""

import pandas as pd
from table_data import only_page

import tabsummary as ts

VISITS = pd.DataFrame(
    {
        "id": [1, 1, 2, 2, 3, 3, 4, 4],
        "arm": ["A", "A", "A", "A", "B", "B", "B", "B"],
        "visit": ["Week 1", "Week 2"] * 4,
        "value": [1.0, None, 2.0, None, None, None, 4.0, 5.0],
    }
)


def visit(name, **words):
    rows = VISITS[VISITS["visit"] == name]
    return ts.table(rows, id="id", labels={"value": "Weight"}, **words)


def labels(page):
    return [row[0] for row in page.rows]


def says_missing(page):
    return [text for text in page.notes if "missing" in text.lower()]


def test_nobody_asked_so_no_row_and_no_note_counts_the_missing_values() -> None:
    for words in ({"columns": "arm", "total": "Total"}, {}):
        table = visit("Week 2", **words).add_summary("value", stats=["mean", "median"])
        page = only_page(table)
        assert "Missing" not in labels(page)
        assert says_missing(page) == []
    words = {"id": "id", "columns": "arm"}
    for place in ({"row_groups": "visit"}, {"pages": "visit"}):
        table = ts.table(VISITS, **words, **place).add_summary("value", stats="mean")
        assert [says_missing(page) for page in table.pages] == [[]] * len(table.pages)


def test_the_statistic_missing_prints_a_row() -> None:
    table = visit("Week 2", columns="arm").add_summary(
        "value", stats=["mean", "missing"]
    )
    # Subjects 1 and 2 of A, and 3 of B.
    assert only_page(table).rows[-1] == ("Missing", ["2", "1"])


def test_a_count_of_those_with_a_value_has_no_row_for_the_others() -> None:
    people = pd.DataFrame({"arm": ["A", "A", "B"], "sex": ["F", None, None]})
    table = ts.table(people, one_row_per_subject=True, columns="arm")
    page = only_page(table.add_count("sex", denominator="with_value"))
    assert labels(page) == ["F"]
    assert says_missing(page) == []
    # As a part of the 100 % they have a row, or the rows would not add up.
    assert labels(only_page(table.add_count("sex"))) == ["F", "Missing"]
    named = table.add_count("sex", denominator="with_value").replace_text(
        {"F": "Women"}
    )
    assert "Missing" not in str(named)
    asked = ts.table(
        people,
        one_row_per_subject=True,
        levels={"sex": {"Women": "F", "Not known": None}},
    )
    page = only_page(asked.add_count("sex", denominator="with_value"))
    assert labels(page) == ["Women", "Not known"]
