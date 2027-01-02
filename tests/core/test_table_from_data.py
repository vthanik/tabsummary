"""Odd data, and every statistic calculated again with pandas and scipy.

``make.py`` holds eight subjects made by hand, so that every number is known.
"""

from __future__ import annotations

import datetime as dt
import decimal
import statistics
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from make import EVENTS, PEOPLE
from scipy import stats as scipy_stats
from table_data import heading, n_of, only_page, row, stops

import tabsummary as ts


def table(data: Any = PEOPLE, columns: Any = "arm", **words: Any) -> Any:
    return ts.table(data, one_row_per_subject=True, columns=columns, **words)


def one(data: Any, stats: Any, name: str = "x", **words: Any) -> list[str]:
    """The cells of one row with this statistic."""
    page = only_page(table(data, None, **words).add_summary(name, stats=stats))
    (cells,) = [c for _, c in page.rows if any(c)]
    return list(cells)


def names(page: Any) -> list[str]:
    return [label.strip() for label, _ in page.rows]


# ---- every statistic again


def test_every_statistic_again() -> None:
    r = np.random.default_rng(1)
    data = pd.DataFrame(
        {"arm": r.choice([*"abc"], 300), "x": r.lognormal(1, 0.7, 300).round(2)}
    )
    data.loc[::17, "x"] = None
    words = ["n", "missing", "mean (ci)", "sd", "se", "variance", "median", "min",
             "max", "sum", "cv", "geometric mean", "geometric cv", "skewness", "iqr",
             "range", "q1", "q3"]  # fmt: skip
    found = table(data).add_summary("x", stats=words).numbers
    for arm, own in data.groupby("arm"):
        x = own["x"].dropna()
        half = scipy_stats.t.ppf(0.975, len(x) - 1) * x.sem()
        q1, q3 = np.percentile(x, [25, 75], method="averaged_inverted_cdf")
        want = {
            "n": len(x), "missing": own["x"].isna().sum(), "mean": x.mean(),
            "mean ci low": x.mean() - half, "mean ci high": x.mean() + half,
            "sd": x.std(), "se": x.sem(), "variance": x.var(), "median": x.median(),
            "min": x.min(), "max": x.max(), "sum": x.sum(),
            "cv": 100 * x.std() / x.mean(), "skewness": x.skew(),
            "geometric mean": statistics.geometric_mean(x),
            "geometric cv": 100 * np.sqrt(np.exp(np.log(x).var()) - 1),
            "range": x.max() - x.min(), "q1": q1, "q3": q3, "iqr": q3 - q1,
        }  # fmt: skip
        mine = found[found["group"] == arm].set_index("statistic")["value"]
        for word, value in want.items():
            ours = mine[word]
            assert ours == pytest.approx(value, rel=1e-12), (arm, word)


def test_the_text_of_every_number_is_in_its_cell() -> None:
    made = table(total=True).add_summary("age", "weight").add_count("sex", "grade")
    cells = " ".join(c for _, row in only_page(made).rows for c in row)
    texts = [t for t in made.numbers["text"] if t]
    assert len(texts) > 50
    for text in texts:
        assert text in cells


# ---- few values, or none


def test_a_numeric_column_without_any_value() -> None:
    empty = PEOPLE.assign(x=pd.Series([None] * 8, dtype=float))
    page = only_page(table(empty).add_summary("x", stats=["n", "mean (sd)"]))
    assert [[*c] for _, c in page.rows if any(c)] == [["0", "0"], ["NE", "NE"]]


def test_minus_zero_does_not_print() -> None:
    data = pd.DataFrame({"x": [-0.4, 0.3, 0.04, 0.0]})
    assert one(data, "{mean:.1f}") == ["0.0"]


def test_a_logarithm_of_zero_does_not_exist_and_the_note_says_why() -> None:
    data = pd.DataFrame({"x": [0, 0, -1.5, 4]})
    made = table(data, None).add_summary("x", stats="geometric mean")
    page = only_page(made)
    assert page.rows[0][1][0] == "NE"
    assert any(n.startswith("x: 2 values are 0 and 1 is negative") for n in page.notes)


# ---- kinds of values


DAYS = [dt.date(2024, 3, 1), None, dt.date(2023, 12, 31)]


@pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])
def test_dates_have_a_first_and_a_last_day(make: Any) -> None:
    data = make({"x": DAYS})
    assert one(data, "min, max") == ["2023-12-31, 2024-03-01"]
    assert one(data, "n") == ["2"]


def test_small_numbers_of_a_32_bit_column_print_as_they_were() -> None:
    data = pd.DataFrame({"x": np.array([5.1, 5.1], np.float32)})
    assert one(data, "min") == ["5.1"]


@pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])
def test_decimals_of_a_database_are_numbers(make: Any) -> None:
    data = make({"x": [decimal.Decimal("1.50"), decimal.Decimal("2.50")]})
    assert one(data, "mean") == ["2.00"]


def test_what_is_no_data_frame_stops() -> None:
    stops(lambda: table(pl.from_pandas(PEOPLE).lazy()), r"LazyFrame.*\.collect")
    stops(lambda: table({"age": [1]}), "Polars or PyArrow, not 'dict'")
    twice = pd.DataFrame([[1, 2]], columns=["age", "age"])
    stops(lambda: table(twice, None), "two variables 'age'")
    other = pd.DataFrame([[1, 2]], columns=["1", 1])
    stops(lambda: table(other, None), "two variables '1'")
    lists = pd.DataFrame({"x": [[1], [2]]})
    stops(lambda: only_page(table(lists, None).add_count("x")), "lists")


def test_names_that_are_numbers() -> None:
    wide = pd.DataFrame({1: [1, 2, 3], 2020: ["a", "b", "a"]})
    page = only_page(table(wide, "2020").add_summary("1", stats="mean"))
    assert [*page.rows[0][1]] == ["2.0", "2.0"]


@pytest.mark.parametrize("native", ["pandas", "polars"])
def test_strange_names_and_texts(native: str) -> None:
    frame: Any = pd.DataFrame(
        {
            "Größe (cm)": [170.0, 180.0, 165.5],
            "mean": ["n", "sd", "n"],
            "label": ["x" * 200, "ñ", "ñ"],
            "group no": ["<b>A</b>", "label", "indent_level"],
        }
    )
    frame = frame if native == "pandas" else pl.from_pandas(frame)
    made = table(frame, "group no").add_summary("Größe (cm)", stats="median")
    made = made.add_count("mean", "label")
    page = only_page(made)
    assert n_of(page) == {"<b>A</b>": 1, "indent_level": 1, "label": 1}
    assert row(page, "Größe (cm)")[2] == "180.0"
    assert row(page, "sd") == ["0", "0", "1 (100)"]
    assert row(page, "x" * 200) == ["1 (100)", "0", "0"]
    html = made.to_gt().as_raw_html()
    assert "&lt;b&gt;A&lt;/b&gt;" in html
    assert "<b>A</b>" not in html


# ---- the order of the values


def counted(data: pd.DataFrame, name: str, **words: Any) -> list[str]:
    made = table(data, None, **words).add_count(name, label=False)
    return names(only_page(made))


VISITS = pd.DataFrame(
    {"visit": ["Week 2", "End", "Baseline", "Week 10"], "visitN": [2, 99, 0, 10]}
)


@pytest.mark.parametrize("other", ["VISITN", "VISITNUM"])
def test_a_visit_follows_its_number_in_adam_and_in_sdtm(other: str) -> None:
    data = VISITS.rename(columns={"visit": "VISIT", "visitN": other}).assign(x=1.5)
    want = ["Baseline", "Week 2", "Week 10", "End"]
    assert counted(data, "VISIT") == want
    below = table(data, None, row_groups="VISIT").add_summary("x", stats="mean")
    assert [n for n in names(only_page(below)) if n != "x"] == want
    beside = only_page(table(data, "VISIT").add_summary("x", stats="mean"))
    assert [heading(c)[0] for c in beside.columns] == want


@pytest.mark.parametrize(
    ("text", "number"),
    [("AVALCAT1", "AVALCA1N"), ("BASECAT1", "BASECA1N"), ("PCHGCAT2", "PCHGCA2N"),
     ("BCHGCAT1", "BCHGCA1N"), ("PBCHGCA1", "PBCHGC1N"), ("CHGCAT1", "CHGCAT1N"),
     ("AEBODSYS", "AEBODSYN"), ("PARAMCD", "PARAMN"), ("AVALC", "AVAL")],
)  # fmt: skip
def test_the_short_number_names_of_adam(text: str, number: str) -> None:
    """ADaMIG 1.3: the number name lost a letter, to have 8 characters."""
    data = pd.DataFrame({text: ["Low", "High", "Mid"], number: [1, 3, 2]})
    assert counted(data, text) == ["Low", "Mid", "High"]


def test_the_order_of_a_categorical_column() -> None:
    kind = pd.CategoricalDtype(["low", "mid", "high"], ordered=True)
    data: Any = pd.DataFrame({"x": pd.Series(["high", "low", "low"], dtype=kind)})
    assert counted(data, "x")[0] == "low"
    page = only_page(table(data, None).add_count("x", label=False))
    assert names(page) == ["low", "mid", "high"]  # nobody has "mid"
    assert row(page, "mid") == ["0"]
    data = pl.DataFrame({"x": ["high", "low"]}, schema={"x": pl.Enum(kind.categories)})
    assert counted(data, "x") == ["low", "mid", "high"]


@pytest.mark.parametrize(
    ("values", "want"),
    [
        ([10, 9, 1.5], ["1.5", "9", "10"]),
        ([True, False], ["Yes", "No"]),
        ([dt.date(2024, 5, 1), dt.date(2023, 1, 1)], ["2023-01-01", "2024-05-01"]),
        (["1", 1, "2"], ["1", "2"]),  # text and number of the same kind are one value
        (["A", "A ", "B"], ["A", "B"]),
        (["Week 10", "Week 2", "Baseline"], ["Baseline", "Week 2", "Week 10"]),
        ([">80", "<65", "65-80"], ["<65", "65-80", ">80"]),
    ],
)
def test_the_order_of_other_kinds(values: list[Any], want: list[str]) -> None:
    data = pd.DataFrame({"x": pd.Series(values, dtype=object)})
    assert counted(data, "x") == want


def test_a_class_can_stand_for_no_value() -> None:
    """One subject has no grade. Three have "high", which the classes leave out."""
    levels = {"grade": {"low": "low", "?": None}}
    made = table(columns=None, levels=levels).add_count("grade", label=False)
    page = only_page(made)
    assert names(page) == ["low", "?"]
    assert row(page, "low") + row(page, "?") == ["4 (50.0)", "1 (12.5)"]
    assert any("3 subjects" in n and "high" in n for n in page.notes)


def test_a_value_that_looks_like_a_rule_is_text_in_a_text_column() -> None:
    days = pd.DataFrame({"arm": ["A", "A", "B"], "days": ["<= 30"] * 3})
    levels = {"days": {"In": "<= 30", "After": ["> 30"]}}
    page = only_page(table(days, levels=levels).add_count("days"))
    assert row(page, "In") == ["2 (100)", "1 (100)"]
    assert row(page, "After") == ["0", "0"]


# ---- the treatments


def test_numbers_and_yes_or_no_as_treatments() -> None:
    data = PEOPLE.assign(dose=[0, 54, 54, 0, 81, 81, 0, 54.0])
    levels = {"dose": {"0": 0, "54": 54, "81": 81, "Any": [54, 81]}}
    page = only_page(table(data, "dose", levels=levels).add_count("sex"))
    assert n_of(page) == {"0": 3, "54": 3, "81": 2, "Any": 5}
    assert list(n_of(only_page(table(data, "dose").add_count("sex")))) == [
        "0", "54", "81",
    ]  # fmt: skip
    known = PEOPLE[PEOPLE["smoker"].notna()]
    assert n_of(only_page(table(known, "smoker").add_count("sex"))) == {
        "Yes": 3, "No": 4,
    }  # fmt: skip


def test_classes_of_treatments_that_overlap_count_everybody_once() -> None:
    data = PEOPLE.assign(arm=["A", "A", "B", "B", "C", "C", "C", "C"])
    levels = {"arm": {"A": "A", "B": "B", "C": "C", "A or B": ["A", "B"]}}
    page = only_page(table(data, levels=levels, total=True).add_count("sex"))
    assert n_of(page) == {"A": 2, "B": 2, "C": 4, "A or B": 4, "Total": 8}


def test_a_treatment_without_subjects_stays() -> None:
    made = table(levels={"arm": ["A", "B", "C"]}).add_count("sex")
    page = only_page(made.add_summary("age", stats=["n", "mean (sd)"]))
    assert n_of(page) == {"A": 4, "B": 4, "C": 0}
    assert row(page, "F")[2] == "0"
    assert row(page, "Mean (SD)")[2] == "NE"


def test_who_has_another_treatment_is_named_in_a_note() -> None:
    page = only_page(table(levels={"arm": ["A"]}).add_count("sex"))
    assert n_of(page) == {"A": 4}
    assert any("4 subjects" in note and "arm" in note for note in page.notes)


def test_a_treatment_as_number_and_as_text_is_the_same() -> None:
    people = PEOPLE.assign(arm=[1] * 4 + [2] * 4)
    events = pd.DataFrame({"id": [1, 5], "arm": ["1", "2"], "term": "Rash"})
    data = ts.subject_data(people, id="id", by="arm")
    page = only_page(data.table(events).add_count("term"))
    assert row(page, "Rash") == ["1 (25.0)", "1 (25.0)"]


# ---- the highest value


def test_the_highest_change_with_values_on_both_sides_of_zero() -> None:
    events = EVENTS.assign(change=[-10, 40, 20, 35, None, 20, -10, 50, 20, 20])
    levels = {"change": {"30 or less": "<=30", "Above 30": ">30"}}
    data = ts.subject_data(PEOPLE, id="id", by="arm")
    made = data.table(events, per_subject={"change": "highest"}, levels=levels)
    page = only_page(made.add_count("change", stats="n"))
    worst = events.merge(PEOPLE, on="id").groupby(["arm", "id"])["change"].max()
    for i, arm in enumerate("AB"):
        assert row(page, "Above 30")[i] == str((worst[arm] > 30).sum())
        assert row(page, "30 or less")[i] == str((worst[arm] <= 30).sum())


# ---- names


def test_where_the_text_of_a_column_comes_from() -> None:
    """A dictionary of the call, then the table, then the data of the subjects."""
    own = PEOPLE.copy()
    own.attrs["labels"] = {"age": " Age (years) ", "weight": "", "sex": None}

    def text(made: Any) -> str:
        return names(only_page(made.add_summary("age", stats="mean")))[0]

    assert text(table(own)) == "Age (years)"
    assert text(table(own, labels={"age": "Years"})) == "Years"
    assert names(only_page(table(own).add_summary("weight", stats="n")))[0] == "weight"
    people = ts.subject_data(own, id="id", by="arm")
    lab = pd.DataFrame({"id": [1, 2], "age": [60, 70]})
    assert text(people.table(lab)) == "Age (years)"
    lab.attrs["labels"] = {"age": "of the table"}
    assert text(people.table(lab)) == "of the table"
    said = ts.subject_data(own, id="id", by="arm", labels={"age": "said once"})
    assert text(said.table(lab)) == "said once"
    assert text(said.table(lab, labels={"age": "said here"})) == "said here"


def test_a_text_stays_after_a_merge_that_loses_it() -> None:
    people = ts.subject_data(PEOPLE, id="id", by="arm", labels={"age": "Age (years)"})
    merged = pd.DataFrame({"id": [1, 2]}).merge(PEOPLE, on="id")
    assert merged.attrs == {}
    page = only_page(people.table(merged).add_summary("age", stats="mean"))
    assert names(page)[0] == "Age (years)"


def test_one_subject_has_no_spread() -> None:
    alone = PEOPLE.iloc[[0]].rename(columns={"age": "x"})
    assert one(alone, "mean (sd)") == ["60.0 (NE)"]
    assert one(alone, "mean (ci)") == ["60.0 (NE)"]


def test_the_note_on_logarithms_counts_only_the_values_of_the_row() -> None:
    data = pd.DataFrame({"x": [0, 0, -1.5, 4]})
    made = table(data, None).add_summary("x", stats="geometric mean", where={"x": ">0"})
    assert not any("negative" in n for n in only_page(made).notes)


def test_dates_have_no_standard_deviation() -> None:
    made = table(pd.DataFrame({"x": DAYS}), None).add_summary("x")
    page = only_page(made)
    assert not any("NE" in c for _, cells in page.rows for c in cells)
    assert names(page) == ["n", "Median", "Min, Max"]
    data = pd.DataFrame({"x": DAYS, "y": range(len(DAYS))})
    both = table(data, None).add_summary("y", "x")
    assert names(only_page(both)).count("Mean (SD)") == 1


@pytest.mark.parametrize("stats", ["mean (sd)", ["n", "sd"], {"own": len}])
def test_a_statistic_that_no_date_has_stops(stats: Any) -> None:
    data = pd.DataFrame({"x": DAYS})
    stops(
        lambda: table(data, None).add_summary("x", stats=stats),
        "does not fit x, a variable of dates", "median", "missing", "percentiles",
    )  # fmt: skip


LABS = pd.DataFrame(
    {"id": [1, 2, 3, 1, 2, 3], "test": [*"AAABBB"], "value": [1.0, 2, 3, 4, 5, 6]}
)  # fmt: skip


@pytest.mark.parametrize(
    ("value", "unit"),
    [("value", "value_unit"), ("value", "value_units"), ("value", "valueu"),
     ("VALUE", "VALUEU"), ("RESN", "RESU")],
)  # fmt: skip
def test_two_units_in_one_mean_warn(value: str, unit: str) -> None:
    data = LABS.rename(columns={"value": value})
    data = data.assign(**{unit: ["g", "g", "g", "g", "kg", None]})
    tests = ts.table(data, id="id", row_groups="test")
    with pytest.warns(ts.SummaryWarning, match="2 units in one cell") as said:
        only_page(tests.add_summary(value))
    assert len(said) == 1
    text = str(said[0].message)
    assert "(test = B): g, kg." in text
    assert f"where={{'{unit}': 'g'}}" in text


def test_one_unit_for_each_mean_is_quiet() -> None:
    """The tests have their own units, or where= chose one. A count needs none."""
    data = LABS.assign(value_unit=["g", "g", "g", "l", "l", "l"])
    tests = ts.table(data, id="id", row_groups="test")
    only_page(tests.add_summary("value"))
    data = LABS.assign(value_unit=["g", "g", "g", "l", "g", "l"])
    tests = ts.table(data, id="id", row_groups="test")
    only_page(tests.add_summary("value", where={"value_unit": "l"}))
    only_page(tests.add_summary("value", stats="n"))
    numbers = LABS.assign(valueu=[1, 2, 3, 4, 5, 6])
    only_page(ts.table(numbers, id="id", row_groups="test").add_summary("value"))


def test_numbers_that_are_written_as_text_stop() -> None:
    data = pd.DataFrame({"x": ["1.5", "2.5", None]})
    stops(lambda: table(data, None).add_summary("x"), "numbers as text", "Convert")


def test_an_ordered_categorical_says_which_text_is_the_highest() -> None:
    """Subject 1 has a mild and a deadly rash."""
    words = {1: "mild", 2: "severe", 3: "deadly"}
    kind = pd.CategoricalDtype([*words.values()], ordered=True)
    events = EVENTS.assign(word=EVENTS["grade"].map(words).astype(kind))
    data = ts.subject_data(PEOPLE, id="id", by="arm")
    made = data.table(events, per_subject={"word": "highest"}, where={"term": "Rash"})
    page = only_page(made.add_count("word"))
    assert row(page, "deadly") == ["1 (25.0)", "0"]
    assert row(page, "severe") == ["0", "1 (25.0)"]


def test_the_middle_of_two_times_of_day_and_of_two_periods() -> None:
    """10:00 and 16:00: 13:00 is in the middle. 1 day and 4 days: 2.5 days."""
    day = pd.to_datetime(["2024-01-01 10:00", "2024-01-01 16:00"])
    data = pd.DataFrame({"at": day, "long": pd.to_timedelta([1, 4], unit="D")})
    for made in (data, pl.from_pandas(data)):
        table = ts.table(made, one_row_per_subject=True).add_summary(
            "at", "long", stats="median"
        )
        page = only_page(table)
        assert row(page, "at") == ["2024-01-01 13:00:00"]
        assert row(page, "long") == ["2.5"]


def test_the_time_between_two_dates_is_a_time_to_an_event() -> None:
    start = pd.to_datetime(
        ["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-31", "2024-03-01"]
    )
    data = pd.DataFrame({"between": pd.Timestamp("2024-03-31") - start, "died": 1})
    data["days"] = [90, 89, 87, 60, 30]  # counted by hand
    between, days = (
        only_page(
            ts.table(data, one_row_per_subject=True, labels={name: "Time"})
            .add_survival(time=name, time_unit="days", event={"died": 1})
        ).rows
        for name in ("between", "days")
    )  # fmt: skip
    assert between == days


def test_an_empty_flag_counts_as_no() -> None:
    """SDTM and ADaM write Y or nothing: 1 of 2 died, and not 1 of 1."""
    data = pd.DataFrame({"g": [*"aabb"], "died": ["Y", None, "", None]})
    table = ts.table(data, one_row_per_subject=True, columns="g")
    page = only_page(table.add_count(rows={"Died": {"died": "Y"}}))
    assert row(page, "Died") == ["1 (50.0)", "0"]


def test_a_list_can_hold_limits_of_dates_and_times() -> None:
    """Two of five days are before February or from 1 May on, as with numbers."""
    days = ["2024-01-05", "2024-02-01", "2024-03-09", "2024-05-01", None]
    for column in (pd.to_datetime(pd.Series(days)), pd.Series(days)):
        table = ts.table(pd.DataFrame({"day": column}), one_row_per_subject=True)
        for first in ("<2024-02-01", "2024-02-01"):
            either = {"day": [first, ">=2024-05-01"]}
            page = only_page(table.add_count(rows="x", where=either))
            assert row(page, "x") == ["2 (40.0)"]
    clock = pd.DataFrame({"at": ["07:10", "08:30", "12:00"]})
    hours = {"at": ["<08:00", ">=12:00"]}
    table = ts.table(clock, one_row_per_subject=True).add_count(rows="x", where=hours)
    assert row(only_page(table), "x") == ["2 (66.7)"]
