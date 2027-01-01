"""The N of a section stands behind its name if the columns are no treatments.

"(N=3)" below the heading "0" would read as if three subjects had a value at hour 0.
"""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": ["A", "A", "A", "B", "B"]})
VALUES = pd.DataFrame(
    {"id": [1, 2, 3, 4, 5] * 2, "hour": [0] * 5 + [1] * 5, "x": range(10)}
)


def table(**words):
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    return study.table(VALUES, **words).add_summary("x", stats=["n", "mean"])


@pytest.mark.parametrize("where", ["sections", "subgroups"])
def test_n_behind_the_name(where):
    lines = [
        line.strip()
        for line in repr(table(columns="hour", **{where: "arm"})).splitlines()
    ]
    assert "A (N=3)" in lines
    assert "B (N=2)" in lines


def test_one_column_and_treatments_keep_n_in_the_column():
    both = repr(table(columns=["arm", "hour"]))
    assert "(N=3)" in both  # above the hours of the treatment
    one = ts.subject_data(PEOPLE, id="id", by="arm").table(
        columns=False, sections="arm"
    )
    assert any(
        line.startswith("A ") and line.endswith("(N=3)")
        for line in map(str.rstrip, repr(one.add_summary("id", stats="n")).splitlines())
    )


def test_great_tables_keeps_it():
    pytest.importorskip("great_tables")
    made = table(columns="hour", sections="arm").to_great_tables()
    assert "A (N=3)" in made.as_raw_html()
