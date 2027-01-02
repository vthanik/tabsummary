"""Many combinations of the words of a table: no count is larger than its 100 %.

This test knows no right numbers. It sees a number that cannot be right, for example
a percentage above 100, in a combination that no other test names.
"""

from __future__ import annotations

from itertools import product

import pytest
from table_data import EVENTS, InputError, safety, share_of

PLACES = [
    {},
    {"columns": ["arm", "sev"]},
    {"columns": ["arm", "sex"]},
    {"columns": ["sex", "arm"]},
    {"row_groups": "sex"},
    {"row_groups": "sev"},
    {"row_groups": ["class", "sev"]},
    {"pages": "arm", "columns": "sex"},
    {"pages": "sex", "row_groups": "class"},
    {"subgroups": "sex"},
    {"total": True, "columns": ["arm", "sev"]},
]
BASES = [
    "column_n",
    "with_value",
    "with_record",
    "row_total",
    "sex",
    "arm",
    "sev",
    "class",
]
ROWS = [
    ((), None), (("term",), None), (("term",), "class"), (("sev",), None),
    (("class",), "sev"), (("sex",), None),
]  # fmt: skip
"""The variable of the rows, and the one in which it stands."""
RISKS = [None, {"Headache": {"sex": "F"}}]
ORDER = ["MILD", "MODERATE", "SEVERE"]


@pytest.mark.parametrize("pick", [ORDER, "each"], ids=["highest", "each"])
def test_no_count_is_larger_than_its_100_percent(pick: object) -> None:
    made = 0
    places = product(PLACES, BASES, ROWS, RISKS, ["Any", None])
    for place, of, (names, outer), risk, label in places:
        words = {**share_of(of), "stats": "n/N (%)", "at_risk": risk}
        try:
            table = safety().table(EVENTS, per_subject={"sev": pick}, **place)
            numbers = table.add_count(*names, inside=outer, rows=label, **words)
            numbers = numbers.numbers
        except InputError:
            continue
        made += 1
        percent = numbers[numbers["statistic"] == "percent"]
        wrong = percent[percent["count"] > percent["denominator"]]
        assert wrong.empty, (place, of, names, risk, wrong.to_dict("records")[:2])
    assert made > 500, made
