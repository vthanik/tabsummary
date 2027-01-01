"""``subject_data``: said once, and every table follows."""

import time

import pandas as pd
from make import PEOPLE

import tabsummary as ts
from tabsummary._data import Data
from tabsummary._groups import levels_of, values_by_level


def people(**words):
    return ts.subject_data(PEOPLE, **{"id": "id", "by": "arm", **words})


def test_the_print_says_who_is_counted():
    assert str(people()) == "8 subjects\nby arm: A (N = 4), B (N = 4)"
    assert str(people(by=None)) == "8 subjects"
    assert str(people(by=["arm", "sex"])).startswith(
        "8 subjects\nby arm and sex: A | F"
    )


def test_the_values_of_each_level_are_those_of_the_levels():
    data = Data(pd.DataFrame({
        "text": ["b", "a", "a ", None, "b"], "mixed": ["1", 1, 2, "x", None],
        "answer": ["Yes", "No", "Yes", "Yes", None],
        "arm": ["Low", "High", "Low", "0 mg", "0 mg"],
        "armn": [2, 3, 2, 1, 1],
        "kind": pd.Categorical(["y", "x", "y", None, "x"], ["z", "y", "x"]),
    }))  # fmt: skip
    for name in data.names:
        values = data.codes(name)[1]
        want = {
            one.label: [v for v, hit in zip(values, one.hits, strict=False) if hit]
            for one in levels_of(data, name)
        }
        found = values_by_level(data, name)
        assert found == want and [*found] == [*want], name
    assert values_by_level(data, "text")["a"] == ["a", "a "]


def test_the_time_of_a_part_does_not_grow_with_the_square_of_the_subjects():
    many = 20_000  # took 11 seconds with a walk over all values for each value
    data = pd.DataFrame({
        "id": [f"S{i}" for i in range(many)], "arm": ["A", "B"] * (many // 2),
        "sex": ["F", "F", "M", "M"] * (many // 4), "age": range(many),
    })  # fmt: skip
    subjects = ts.subject_data(data, id="id", by="arm")
    begin = time.process_time()
    parts = [subjects._part({"sex": [sex]}) for sex in ("F", "M")]
    assert [part.n for part in parts] == [many // 2] * 2
    assert time.process_time() - begin < 4
