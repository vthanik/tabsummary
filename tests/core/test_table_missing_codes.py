"""``na_values={"AGE": [999]}``: the same table as after ``replace`` in pandas."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pyarrow as pa
import pytest
from table_data import only_page, stops

import tabsummary as ts

RNG = np.random.default_rng(11)
SIZE = 80
RAW = pd.DataFrame(
    {
        "id": [f"S{i:02d}" for i in range(SIZE)],
        "arm": RNG.choice(["A", "B"], SIZE),
        "age": RNG.choice([44, 51, 63, 70, 82, 999], SIZE),
        "LBALT": RNG.choice([10.5, 20.0, 31.25, -9.0], SIZE),
        "LBAST": RNG.choice([8.0, 12.0, -9.0, -8.0], SIZE),
        "change": RNG.choice([-9.0, 0.0, 9.0], SIZE),
        "race": RNG.choice(["X", "Y", "UNK"], SIZE),
    }
)
CODES = {"age": [999], "LB*": [-9, -8], "race": "UNK"}
CLEAN = RAW.assign(
    age=RAW.age.replace(999, np.nan),
    LBALT=RAW.LBALT.replace(-9, np.nan),
    LBAST=RAW.LBAST.replace([-9, -8], np.nan),
    race=RAW.race.replace("UNK", None),
)
VISITS = pd.DataFrame(
    {
        "id": np.repeat(RAW.id.to_numpy(), 2),
        "age": np.repeat(RAW.age.to_numpy(), 2),
        "visit": ["Week 1", "Week 2"] * SIZE,
        "value": RNG.choice([1.0, 2.0, 4.0, 999.0], 2 * SIZE),
    }
)
CLEAN_VISITS = VISITS.assign(
    age=VISITS.age.replace(999, np.nan), value=VISITS.value.replace(999, np.nan)
)


def study(data: Any, **words: Any) -> Any:
    return ts.subject_data(data, id="id", by="arm", **words)


def rows(made: Any) -> Any:
    return only_page(made).rows


def steps(table: Any) -> Any:
    return table.add_summary("age", "LB*", "change").add_count("race")


def note(made: Any, start: str) -> list[str]:
    return [one for one in only_page(made).notes if one.startswith(start)]


def test_the_table_is_that_of_the_clean_data() -> None:
    assert rows(steps(study(RAW, na_values=CODES).table())) == rows(
        steps(study(CLEAN).table())
    )
    one = ts.table(RAW, id="id", columns="arm", na_values=CODES)
    assert rows(steps(one)) == rows(steps(ts.table(CLEAN, id="id", columns="arm")))
    mean = CLEAN[CLEAN.arm == "A"].age.mean()
    shown = ts.table(RAW, id="id", columns="arm", na_values=CODES)
    assert rows(shown.add_summary("age", stats="mean"))[0][1][0] == f"{mean:.1f}"


@pytest.mark.parametrize("where", [{"age": ">60"}, {"LBAST": "<9"}, {"race": "!=X"}])
def test_it_comes_before_every_condition(where: Any) -> None:
    short = study(RAW, na_values=CODES, where=where).table().add_count("race")
    assert rows(short) == rows(study(CLEAN, where=where).table().add_count("race"))
    short = study(RAW, na_values=CODES).table().add_count(rows="This", where=where)
    long = study(CLEAN).table().add_count(rows="This", where=where)
    assert rows(short) == rows(long)


def test_it_comes_before_where_of_the_table() -> None:
    words: dict[str, Any] = {"where": {"value": ">1"}}
    short = study(RAW).table(VISITS, na_values={"value": [999]}, **words)
    long = study(RAW).table(CLEAN_VISITS, **words)
    counted = [rows(x.add_count(rows="Above 1")) for x in (short, long)]
    assert counted[0] == counted[1]


def test_the_records_lose_the_codes_of_the_subjects_too() -> None:
    def made(people: Any, visits: Any, **codes: Any) -> Any:
        table = people.table(visits, per_subject={"age": "each"}, **codes)
        return table.add_count(rows="Old", where={"age": ">60"}).add_summary(
            "value", row_groups="visit"
        )

    short = made(study(RAW, na_values=CODES), VISITS, na_values={"value": [999]})
    assert rows(short) == rows(made(study(CLEAN), CLEAN_VISITS))


def test_the_data_of_one_step_lose_them() -> None:
    def made(table: Any, visits: Any) -> Any:
        return table.add_summary("value", data=visits, where={"visit": "Week 1"})

    short = made(study(RAW).table(na_values={"value": [999]}), VISITS)
    assert rows(short) == rows(made(study(RAW).table(), CLEAN_VISITS))
    one = ts.table(RAW, id="id", columns="arm", na_values={"value": 999})
    long = ts.table(RAW, id="id", columns="arm")
    assert rows(made(one, VISITS)) == rows(made(long, CLEAN_VISITS))


def test_models_and_comparisons_read_the_clean_data() -> None:
    def made(people: Any) -> Any:
        table = people.table().add_summary("change", stats="mean (sd)")
        return table.add_comparison(
            "difference (ci)", reference="A", covariates=["age"]
        )

    short, long = made(study(RAW, na_values=CODES)), made(study(CLEAN))
    assert rows(short) == rows(long)
    assert note(short, "age: ")


def test_figures_read_the_clean_data() -> None:
    short = study(RAW, na_values=CODES).plot.boxplot("age")
    assert str(short.numbers) == str(study(CLEAN).plot.boxplot("age").numbers)
    assert any("values count as missing (999)" in one for one in short.notes)
    pages = study(RAW, na_values=CODES).plot.boxplot("age", pages="race")
    assert any(" of age (999)" in one for one in pages.notes)
    other = study(RAW, na_values=CODES).plot.boxplot("change")
    assert not any("as missing" in one for one in other.notes)


@pytest.mark.parametrize("kind", ["category", "ordered", "polars", "enum", "arrow"])
def test_every_kind_of_data_frame(kind: str) -> None:
    def of(data: pd.DataFrame) -> Any:
        full = ["Y", "X", "UNK"]
        if kind in ("category", "ordered"):
            held = pd.Categorical(data.race, full, ordered=kind == "ordered")
            return data.assign(race=held)
        if kind == "arrow":
            return pa.Table.from_pandas(data, preserve_index=False)
        held = pl.Enum(full) if kind == "enum" else pl.String
        return pl.from_pandas(data).with_columns(pl.col("race").cast(held))

    short = rows(steps(study(of(RAW), na_values=CODES).table()))
    assert not [label for label, _ in short if "UNK" in label]
    long = of(CLEAN)
    if kind in ("category", "ordered"):
        long["race"] = long["race"].cat.remove_categories("UNK")
    if kind == "enum":
        long = long.with_columns(pl.col("race").cast(pl.Enum(["Y", "X"])))
    assert short == rows(steps(study(long).table()))


def test_the_frame_of_the_user_stays() -> None:
    before = RAW.copy()
    rows(steps(study(RAW, na_values=CODES).table()))
    pd.testing.assert_frame_equal(RAW, before)


def test_a_frame_with_another_index() -> None:
    short = study(RAW.set_index(RAW.index[::-1] * 3), na_values=CODES)
    assert rows(steps(short.table())) == rows(steps(study(CLEAN).table()))


def test_whole_numbers_keep_their_decimals() -> None:
    short = study(RAW, na_values=CODES).table().add_count("age", stats="n")
    assert [label.strip() for label, _ in rows(short)][-6:-1] == [
        "44", "51", "63", "70", "82",
    ]  # fmt: skip


def test_the_note_counts_the_values_of_the_variables_that_the_table_uses() -> None:
    people = study(RAW, na_values=CODES, labels={"age": "Age (years)"})
    gone = int((RAW.age == 999).sum())
    assert note(people.table().add_summary("age"), "Age") == [
        f"Age (years): {gone} values count as missing (999)."
    ]
    assert not note(people.table().add_summary("change"), "Age")
    alt, ast = int((RAW.LBALT == -9).sum()), int(RAW.LBAST.isin([-9, -8]).sum())
    assert note(people.table().add_summary("LB*"), "Values") == [
        f"Values that count as missing: {alt} of LBALT (-9), {ast} of LBAST (-9, -8)."
    ]
    older = study(RAW, na_values=CODES, where={"age": ">60"})
    assert note(older.table().add_summary("change"), "age: ")
    assert note(people.table().add_count(rows="Old", where={"age": ">60"}), "Age")


def test_the_note_counts_the_rows_of_the_table_only() -> None:
    week = {"visit": "Week 1"}
    made = study(RAW).table(VISITS, where=week, na_values={"value": [999]})
    here = int(((VISITS.visit == "Week 1") & (VISITS.value == 999)).sum())
    want = [f"value: {here} values count as missing (999)."]
    assert note(made.add_summary("value"), "value") == want
    above = study(RAW).table(
        VISITS, where={**week, "value": ">1"}, na_values={"value": [999]}
    )
    assert note(above.add_count(rows="Above"), "value") == want
    only = study(RAW, na_values=CODES, where={"race": "X"}).table()
    gone = int(((RAW.race == "X") & (RAW.age == 999)).sum())
    assert note(only.add_summary("age"), "Values that") == [
        f"Values that count as missing: {gone} of age (999), "
        f"{int((RAW.race == 'UNK').sum())} of race (UNK)."
    ]


def test_one_value_has_its_own_form() -> None:
    data = pd.DataFrame({"id": [1, 2, 3], "x": [1.0, 2.0, 99.0]})
    made = ts.table(data, id="id", na_values={"x": 99}).add_summary("x")
    assert "x: 1 value counts as missing (99)." in only_page(made).notes


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ([-9], ["name the variable", r'na_values=\{"age": \[-9\]\}']),
        (999, ["name the variable"]),
        ({"agee": [999]}, ["no variable 'agee'", "Did you mean 'age'"]),
        ({"XX*": [999]}, ["no variable fits the pattern 'XX\\*'"]),
        ({"age": [None]}, ["missing value already"]),
        ({"age": [float("nan")]}, ["missing value already"]),
        ({"age": []}, ["write the values"]),
        ({"age": ">900"}, ["is a condition", "998, 999"]),
        ({"race": "!=X"}, ["is a condition"]),
        ({"LB*": [-9], "*T": [-8]}, ["say something different about LBALT"]),
    ],
)
def test_wrong_words_stop(said: Any, words: list[str]) -> None:
    stops(lambda: study(RAW, na_values=said), *words)
    made = lambda: ts.table(RAW, id="id", na_values=said).add_count("arm").pages  # noqa: E731
    stops(made, *words)


def test_a_value_that_nobody_has_warns() -> None:
    with pytest.warns(ts.SummaryWarning, match="age never holds 99, so nothing"):
        study(RAW, na_values={"age": [99, 999]})
    with pytest.warns(ts.SummaryWarning, match="value never holds 99, so nothing"):
        rows(study(RAW).table(VISITS, na_values={"value": 99}).add_summary(
            "value", row_groups="visit"))  # fmt: skip


def test_the_subjects_say_it_in_the_subject_data() -> None:
    stops(
        lambda: study(RAW).table(VISITS, na_values={"age": [999]}),
        "age is a variable of the subject data", "ts.subject_data", "na_values",
    )  # fmt: skip
    stops(lambda: study(RAW).table(na_values={"age": [999]}), "ts.subject_data")


def test_a_code_has_no_row_and_no_condition() -> None:
    people = study(RAW, na_values=CODES)
    for made in (
        lambda: people.table(where={"age": 999}).add_count("race").pages,
        lambda: people.table(levels={"race": ["X", "Y", "UNK"]}).add_count("race")
        .pages,
        lambda: people.table().add_count(rows={"Unknown": {"race": "UNK"}}).pages,
    ):  # fmt: skip
        stops(made, "na_values= says", "None")


def test_finished_numbers_have_no_codes() -> None:
    stops(lambda: ts.table(na_values={"age": [999]}), "na_values=")


def test_an_id_that_is_a_code_stops() -> None:
    stops(lambda: study(RAW, na_values={"id": "S01"}), "id", "empty")


def test_two_patterns_with_the_same_codes_in_another_order_agree() -> None:
    both = {"LB*": [-9, -8], "*AST": [-8, -9.0]}
    made = study(RAW, na_values=both).table().add_summary("LBAST")
    assert rows(made) == rows(study(CLEAN).table().add_summary("LBAST"))


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_a_date_is_the_whole_day_as_in_where(frame: Any) -> None:
    times = ["2024-03-04 00:00", "2024-03-04 08:30", "2024-03-05 08:30", "2024-05-01"]
    days = [pd.Timestamp(one).to_pydatetime() for one in times]
    for column in (days, [one.isoformat() for one in days]):
        data = frame({"id": [1, 2, 3, 4], "day": column})
        for code, left in (("2024-03-04", "2"), ("2024-03", "1"), (days[1], "3")):
            made = ts.table(data, id="id", na_values={"day": [code]})
            assert rows(made.add_count(rows="Any", where={"day": "!="}, stats="n")) == [
                ("Any", [left])
            ]
    made = ts.table(data, id="id", na_values={"day": "2024-03-04"}).add_count("day")
    assert note(made, "day") == ["day: 2 values count as missing (2024-03-04)."]


def test_a_code_in_the_order_of_per_subject_stops() -> None:
    order = ["X", "Y", "UNK"]
    people = study(RAW, na_values=CODES)
    stops(
        lambda: people.table(per_subject={"race": order}).add_count("race").pages,
        "per_subject=: 'UNK' of race is a missing value, because na_values= says so",
        r"\{'race': \['X', 'Y', None\]\}",
    )
    made = people.table(per_subject={"race": ["X", "Y", None]}).add_count("race")
    assert rows(made) == rows(study(CLEAN).table().add_count("race"))


def test_a_listing_has_no_place_for_codes() -> None:
    people = study(RAW)
    stops(
        lambda: people.listing(VISITS, columns=["id"], na_values={"value": [999]}),
        "a listing prints the records as they are", "empty in your data first",
    )  # fmt: skip
    stops(
        lambda: people.table(VISITS).add_summary("value", na_values={"value": [999]}),
        r'write it in table\(\): na_values=\{"value": \[999\]\}',
    )
    stops(
        lambda: people.table(VISITS).add_count("visit", missing="no"), 'row "Missing"'
    )


def test_the_note_counts_the_records_of_the_steps() -> None:
    lost = VISITS.value == 999
    made = study(RAW).table(VISITS, na_values={"value": [999]})
    first = made.add_summary("value", where={"visit": "Week 1"})
    here = int((lost & (VISITS.visit == "Week 1")).sum())
    assert 0 < here < lost.sum()
    want = f"value: {here} values count as missing (999)."
    assert note(first, "value") == [want]
    own = made.add_summary("value", where={"visit": "Week 1"}, data=VISITS)
    assert note(own, "value") == [want]
    both = first.add_summary("value", where={"visit": "Week 2"})
    every = [f"value: {int(lost.sum())} values count as missing (999)."]
    assert note(both, "value") == every
    above = made.add_count(rows="Above", where={"value": ">1", "visit": "Week 1"})
    assert note(above, "value") == [want]
    chosen = study(RAW).table(
        VISITS, na_values={"value": [999]}, per_subject={"value": "highest"}
    )
    assert note(chosen.add_count(rows="Any"), "value") == every


def test_the_note_counts_the_subjects_of_a_step_on_the_subjects() -> None:
    made = study(RAW, na_values={"age": [999]}, where={"race": ["X", "Y"]}).table()
    arm = (RAW.arm == "A") & (RAW.age == 999)
    here = int((arm & (RAW.race != "UNK")).sum())
    shown = made.add_summary("age", where={"arm": "A"})
    assert note(shown, "age") == [f"age: {here} values count as missing (999)."]
    risk = made.add_count(rows="Any", at_risk={"arm": "A"}, where={"age": ">50"})
    assert note(risk, "age") == [f"age: {here} values count as missing (999)."]
