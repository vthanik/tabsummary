"""The highest value of a subject, or its highest class: 50 beside 10, or 60 beside 30?

The expected numbers are counted with pandas.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from table_data import only_page, stops

import tabsummary as ts

RNG = np.random.default_rng(8)
SIZE = 40
PEOPLE = pd.DataFrame({
    "id": range(SIZE), "arm": ["A", "B"] * (SIZE // 2),
    "sex": ["F", "F", "M", "M"] * (SIZE // 4),
})  # fmt: skip
LABS = pd.DataFrame({
    "id": np.repeat(np.arange(SIZE), 4),
    "visit": ["Week 1", "Week 1", "Week 2", "Week 2"] * SIZE,
    "value": RNG.permuted(np.tile([8.0, 21.0, 34.0, 55.0], (SIZE, 1)), axis=1).ravel(),
    "limit": RNG.choice([10.0, 20.0, 50.0], 4 * SIZE),
}).merge(PEOPLE, on="id")  # fmt: skip
NAMES = ["Normal", "High", "Very high"]
CLASSES = {
    "Normal": "<=1*limit", "High": ">1*limit, <=3*limit", "Very high": ">3*limit",
}  # fmt: skip
LABS["place"] = np.select(
    [LABS.value <= LABS.limit, LABS.value <= 3 * LABS.limit], [0, 1], 2
)
SAYS = "value: the highest value of a subject decides its class. "


def made(pick: Any, classes: Any = CLASSES, **words: Any) -> Any:
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    frame = words.pop("data", LABS[["id", "visit", "value", "limit"]])
    step = words.pop("step", {"stats": "n"})
    table = people.table(
        frame, levels={"value": classes}, per_subject={"value": pick}, **words
    )
    return table.add_count("value", **step)


def text_of(data: pd.DataFrame, by: list[str], up: bool = True) -> str:
    """Who has a record in a higher class than the one with the highest value."""
    each = data.groupby(by)
    own = data.loc[each.value.idxmax() if up else each.value.idxmin()]
    best = (each.place.max() if up else each.place.min()).to_numpy()
    count = own[own.place.to_numpy() != best].id.nunique()
    assert count > 1
    return f"{count} subjects have another record in a {'higher' if up else 'lower'}"


def notes(page: Any) -> str:
    return " ".join(x for x in page.notes if "decides its class" in x)


def test_the_note_counts_who_has_another_record_in_a_higher_class() -> None:
    table = made("highest")
    text = f"{SAYS}{text_of(LABS, ['id'])} class, because the limit differs."
    assert text in only_page(table).notes
    own = LABS.loc[LABS.groupby("id").value.idxmax()]
    want = [[str(((own.place == i) & (own.arm == a)).sum()) for a in "AB"]
            for i in range(3)]  # fmt: skip
    shown = dict(only_page(table).rows)
    assert [shown[name] for name in NAMES] == want


def test_the_order_of_the_list_does_not_matter() -> None:
    falling = dict(reversed(CLASSES.items()))
    assert text_of(LABS, ["id"]) in notes(only_page(made("highest", falling)))


def test_the_lowest_value() -> None:
    labs = LABS.assign(value=LABS.value.replace(8.0, 15.0))  # above 10, below 20
    labs["place"] = (labs.value > labs.limit) * 1 + (labs.value > 3 * labs.limit)
    said = notes(only_page(made("lowest", data=labs[["id", "value", "limit"]])))
    assert said.startswith("value: the lowest value of a subject decides its class. ")
    assert text_of(labs, ["id"], up=False) in said


def test_each_page_has_its_number_and_each_visit_its_choice() -> None:
    for page, (_, data) in zip(
        made("highest", pages="sex").pages, LABS.groupby("sex"), strict=True
    ):
        assert text_of(data, ["id"]) in notes(page)
    table = made("highest", step={"stats": "n", "row_groups": "visit"})
    assert text_of(LABS, ["id", "visit"]) in notes(only_page(table))


def test_nobody_has_a_higher_class_if_the_limit_is_the_same() -> None:
    same = LABS[["id", "value"]].assign(limit=10.0)
    assert not notes(only_page(made("highest", data=same)))
    plain = {"Low": "<=20", "High": ">20"}
    assert not notes(only_page(made("highest", plain)))


def test_rows_of_another_variable_have_no_note() -> None:
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    words = {"levels": {"value": CLASSES}, "per_subject": {"value": "highest"}}
    table = people.table(LABS.drop(columns="sex"), **words)
    assert not notes(only_page(table.add_count("sex")))
    assert notes(only_page(table.add_count("sex", inside="value")))


def test_a_list_of_the_classes_takes_the_highest_class() -> None:
    table = made(NAMES)
    best = LABS.groupby("id").place.max()
    arm = PEOPLE.set_index("id").arm
    want = [[str(((best == i) & (arm == a)).sum()) for a in "AB"] for i in range(3)]
    shown = dict(only_page(table).rows)
    assert [shown[name] for name in NAMES] == want
    assert not notes(only_page(table))
    assert (
        "Each subject is counted once, at the last class in this order: Normal, High, "
        "Very high." in only_page(table).notes
    )
    frame = pl.from_pandas(LABS[["id", "visit", "value", "limit"]])
    assert str(made(NAMES, data=frame)) == str(table)
    low = dict(only_page(made([*reversed(NAMES)])).rows)
    least = LABS.groupby("id").place.min()
    assert low["Normal"] == [str(((least == 0) & (arm == a)).sum()) for a in "AB"]


def test_an_empty_value_and_a_record_without_a_class() -> None:
    data = pd.DataFrame({
        "id": [0, 0, 1, 2, 2], "value": [50.0, np.nan, np.nan, 99.0, 9.0],
        "limit": [10.0, 10.0, 10.0, np.nan, 10.0],
    })  # fmt: skip
    shown = dict(only_page(made(NAMES, data=data)).rows)
    # Subject 2: the 99 has no limit, so the 9 counts. Subject 1 has no value.
    assert [shown[name] for name in NAMES] == [["1", "0"], ["0", "0"], ["1", "0"]]
    last = dict(only_page(made([*NAMES, None], data=data)).rows)
    assert last["Very high"] == ["0", "0"]


def test_classes_of_a_text() -> None:
    """Their names, or the values of the data, also if one is both."""
    data = LABS.assign(value=LABS.place.map({0: "Normal", 1: "H", 2: "V"}))
    words = {"Normal": "Normal", "High": "H", "Very high": "V"}
    table = made(NAMES, words, data=data)
    assert only_page(table).rows == only_page(made(NAMES)).rows
    assert only_page(made(["Normal", "H", "V"], words, data=data)).rows == (
        only_page(table).rows
    )


@pytest.mark.parametrize(
    ("said", "text"),
    [
        (["Normal", "High"], "does not name the class 'Very high'"),
        (["Normal", "High", "Very hihg"], "no class 'Very hihg'. Did you mean 'Very "),
    ],
)
def test_all_classes_stand_in_the_list(said: list[str], text: str) -> None:
    stops(lambda: made(said).pages, "per_subject=", text)


@pytest.mark.parametrize("pick", ["highest", "lowest"])
@pytest.mark.parametrize(
    "step",
    [
        {"stats": "n"},
        {"denominator": "with_value"},
        {"stats": "n", "row_groups": "visit"},
    ],
)
def test_a_value_without_a_limit_does_not_take_part_in_the_choice(
    pick: str, step: Any
) -> None:
    """It is not counted, so the next value of the subject decides, as the note says."""
    some = LABS[["id", "visit", "value", "limit"]]
    known = np.random.default_rng(3).random(len(some)) > 0.5
    some = some.assign(limit=some.limit.where(known))
    left = some.dropna(subset="limit")
    own = left.loc[left.groupby("id").value.idxmax()]
    assert (own.value < some.groupby("id").value.max().loc[own.id].to_numpy()).any()
    want = only_page(made(pick, data=left, step=step)).rows
    assert only_page(made(pick, data=some, step=step)).rows == want

    def by_rows(data: pd.DataFrame) -> Any:
        people = ts.subject_data(PEOPLE, id="id", by="arm")
        table = people.table(data, per_subject={"value": pick})
        rows = {name: {"value": said} for name, said in CLASSES.items()}
        return only_page(table.add_count(rows=rows, **step)).rows

    assert by_rows(some) == by_rows(left)


@pytest.mark.parametrize("limits", [[None, 50, 50, 50], [None, None, 50, 50]])
def test_a_mean_takes_the_highest_value_also_without_its_limit(limits: Any) -> None:
    labs = pd.DataFrame({"id": [1, 1, 2, 2], "value": [90.0, 40, 30, 20]})
    labs["limit"], labs["other"] = pd.Series(limits, dtype=float), [1.0, 2, 3, 4]
    two = pd.DataFrame({"id": [1, 2], "arm": "A"})
    table = ts.subject_data(two, id="id", by="arm").table(
        labs, levels={"value": CLASSES}, per_subject={"value": "highest"}
    )
    page = only_page(table.add_summary("value", "other", stats=["n", "mean", "max"]))
    numbers = [cells[0] for _, cells in page.rows if cells[0]]
    assert numbers == ["2", "60.0", "90", "2", "2.0", "3"]  # of 90 and 30, and 1 and 3
