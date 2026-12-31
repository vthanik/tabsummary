"""``summary``: every printed number is calculated again with pandas alone."""

import datetime as dt
import statistics

import numpy as np
import pandas as pd
import polars as pl
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabsummary as ts
from tabsummary import InputError, SummaryWarning


def number(table, statistic, group="All", column=None, level=None):
    """The raw number, from ``.numbers``."""
    f = table.numbers
    hit = (f["statistic"] == statistic) & (f["group"] == group)
    hit &= f["column"] == column if column else True
    hit &= f["level"] == level if level else True
    assert hit.sum() == 1, f[hit]
    return f[hit].iloc[0]


# ---- the numbers


def test_what_prints_if_nothing_is_written():
    found = ts.summary(PEOPLE, ["age", "sex", "grade", "smoker"], by="arm")
    assert labels(found) == [
        "age", "  n", "  Mean (SD)", "  Median", "  Min, Max",
        "sex, n (%)", "  F", "  M",
        "grade, n (%)", "  high", "  low", "  Missing", "smoker, n (%)",
    ]  # fmt: skip
    assert row(found, "Mean (SD)") == ["69.0 (8.98)", "67.0 (4.58)"]
    assert row(found, "Min, Max") == ["60, 81", "62, 71"]
    assert row(found, "high") == ["1 (33.3)", "2 (50.0)"]
    assert row(found, "Missing") == ["1", "0"]
    assert row(found, "smoker, n (%)") == ["1 (33.3)", "2 (50.0)"]
    assert found.notes == (
        "Percentages are based on subjects with a non-missing value.",
    )


def test_every_number_again():
    rng = np.random.default_rng(1)
    frame = pd.DataFrame(
        {"arm": rng.choice([*"abc"], 300), "x": rng.lognormal(1, 0.7, 300).round(2)}
    )
    frame.loc[::17, "x"] = None
    words = ["n", "missing", "mean", "sd", "se", "variance", "median", "min", "max",
             "sum", "cv", "geometric mean", "skewness", "iqr", "range"]  # fmt: skip
    found = ts.summary(frame, "x", by="arm").stats(words)
    for arm, own in frame.groupby("arm"):
        x = own["x"].dropna()
        want = {
            "n": len(x), "missing": own["x"].isna().sum(), "mean": x.mean(),
            "sd": x.std(), "se": x.sem(), "variance": x.var(), "median": x.median(),
            "min": x.min(), "max": x.max(), "sum": x.sum(),
            "cv": 100 * x.std() / x.mean(), "skewness": x.skew(),
            "geometric mean": statistics.geometric_mean(x),
            "range": x.max() - x.min(),
        }  # fmt: skip
        for word, value in want.items():
            assert number(found, word, arm)["value"] == pytest.approx(value, rel=1e-12)


def test_quartiles_are_those_of_sas():
    x = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8]})
    assert ts.summary(x, "x").stats("q1, q3, iqr").cell("x, Q1, Q3, IQR") == (
        "2.5, 6.5, 4.0"
    )


def test_numbers_hold_everything_that_prints():
    found = ts.summary(PEOPLE, ["age", "sex"], by="arm").stats(
        ["mean (ci)"], categories="n/N (%)"
    )
    f = found.numbers
    assert f["statistic"].tolist() == (
        ["mean", "mean ci low", "mean ci high"] * 2 + ["missing"] * 2
        + ["n", "N", "percent"] * 4
    )  # fmt: skip
    ci = f[f["statistic"] == "mean ci low"].iloc[0]
    assert (ci["method"], ci["confidence"]) == ("t interval", 0.95)
    share = number(found, "percent", "A", "sex", "F")
    assert (share["count"], share["out_of"], share["value"], share["text"]) == (
        2, 4, 50, "50.0",
    )  # fmt: skip


def test_the_text_of_every_number_is_in_its_cell():
    found = ts.summary(PEOPLE, ["age", "weight", "sex", "grade"], by="arm", total=True)
    cells = " ".join(str(v) for v in found.frame.to_numpy().ravel())
    for text in found.numbers["text"]:
        assert text in cells


# ---- special cases


def test_one_subject_and_nobody():
    one = ts.summary(PEOPLE.iloc[[0]], ["age", "sex"])
    assert one.cell("Mean (SD)") == "60.0 (NE)"
    assert one.stats("mean (ci)").cell("age, mean (95% CI)") == "60.0 (NE)"
    none = ts.summary(PEOPLE.iloc[:0], ["age", "sex"])
    assert row(none, "Mean (SD)") == ["NE"]
    assert "N = 0" in str(none)


def test_a_column_without_any_value():
    found = ts.summary(PEOPLE.assign(x=None), "x", by="arm")
    assert labels(found) == ["x, n (%)", "  Missing"]
    empty = pd.Series([None] * 8, dtype=float)
    found = ts.summary(PEOPLE.assign(x=empty), "x", by="arm")
    assert row(found, "Mean (SD)") == ["NE", "NE"]
    assert row(found, "n") == ["0", "0"]


def test_minus_zero_does_not_print():
    x = pd.DataFrame({"x": [-0.4, 0.3, 0.04, 0.0]})
    found = ts.summary(x, "x").stats("mean").precision(".1f")
    assert found.cell("x, mean") == "0.0"


def test_rare_and_nearly_all():
    x = pd.DataFrame({"x": ["a"] + ["b"] * 2499})
    found = ts.summary(x, "x")
    assert (found.cell("a"), found.cell("b")) == ("1 (<0.1)", "2499 (>99.9)")
    assert number(found, "percent", level="a")["value"] == 0.04


def test_a_logarithm_of_zero_does_not_exist_and_the_note_says_why():
    x = pd.DataFrame({"x": [0, 0, -1.5, 4]})
    found = ts.summary(x, "x").stats(["geometric mean", "mean"])
    assert found.cell("Geometric mean") == "NE"
    assert found.notes[0].startswith("x: 2 values are 0 and 1 is negative; ")
    good = ts.summary(x, "x", where={"x": ">0"}).stats("geometric mean")
    assert good.notes == ()


def test_dates():
    days = [dt.date(2024, 3, 1), None, dt.date(2023, 12, 31)]
    for native in (pd.DataFrame({"d": days}), pl.DataFrame({"d": days})):
        found = ts.summary(native, "d")
        assert labels(found) == ["d", "  n", "  Median", "  Min, Max"]
        assert found.cell("Min, Max") == "2023-12-31, 2024-03-01"
        assert ts.summary(native, "d").stats("mean (sd)").cell("d, min, max") == (
            "2023-12-31, 2024-03-01"
        )
    with pytest.raises(InputError, match=r"d holds dates\. Use n, mean, median"):
        ts.summary(pd.DataFrame({"d": days}), "d").stats({"d": "sd"})
    empty = ts.summary(pd.DataFrame({"d": days, "g": [*"aba"]}), "d", by="g")
    assert empty.cell("Min, Max", "b") == "NE"


# ---- what 100% is


def test_what_100_percent_is():
    def cell(base):
        return ts.summary(PEOPLE, "grade", by="arm", percent_of=base).cell("low", "A")

    assert cell("known") == "2 (66.7)"
    assert cell("group") == "2 (50.0)"
    assert cell("row") == "2 (50.0)"
    found = ts.summary(PEOPLE, "grade", by="arm", percent_of="row", total=True)
    assert row(found, "high") == ["1 (33.3)", "2 (66.7)", "3 (100)"]
    assert "Percentages are based on all subjects in the row." in found.notes
    with pytest.raises(InputError, match=r"percent_of= must be one of"):
        ts.summary(PEOPLE, "grade", percent_of="arm")


def test_the_missing_have_a_percent_if_they_belong_to_the_100_percent():
    def table(base, **words):
        return ts.summary(PEOPLE, "grade", by="arm", percent_of=base, **words)

    assert row(table("known"), "Missing") == ["1", "0"]
    found = table("group", missing="Not known")
    assert row(found, "Not known") == ["1 (25.0)", "0"]
    assert number(found, "percent", "A", level="Not known")["value"] == 25
    assert number(found, "missing", "A")["value"] == 1
    assert row(table("row"), "Missing") == ["1 (100)", "0"]
    more = table("group").stats(categories=["n/N", "%"])
    assert labels(more)[-3:] == ["  Missing", "    n/N", "    %"]
    assert row(more, "Missing > n/N") == ["1/4", "0/4"]
    ages = ts.summary(PEOPLE, "age", by="arm", percent_of="group", missing=True)
    ages = ages.stats("mean")
    assert row(ages, "age, missing") == ["0", "1"]  # beside means, a plain number


# ---- flags=


def test_flags_count_a_condition():
    found = ts.summary(
        PEOPLE, by="arm",
        flags={"70 or older": {"age": ">=70"},
               "Older men": {"age": ">=70", "sex": "M"}},
    )  # fmt: skip
    assert row(found, "70 or older, n (%)") == ["2 (50.0)", "1 (33.3)"]
    assert row(found, "Older men, n (%)") == ["2 (50.0)", "0"]
    assert "Percentages are based on subjects with a non-missing value." in found.notes


def test_none_in_a_flag_counts_the_missing_ones_and_says_so():
    found = ts.summary(PEOPLE, by="arm", flags={"Low?": {"grade": ["low", None]}})
    assert row(found, "Low?, n (%)") == ["3 (75.0)", "2 (50.0)"]
    assert found.notes == ("Low?: includes 1 subject with missing grade.",)
    only = ts.summary(PEOPLE, by="arm", flags={"No grade": {"grade": None}})
    assert row(only, "No grade, n (%)") == ["1 (25.0)", "0"]


# ---- missing=


def test_the_line_of_the_missing_values():
    found = ts.summary(PEOPLE, "grade", by="arm", missing="Not known")
    assert row(found, "Not known") == ["1", "0"]
    hidden = ts.summary(PEOPLE, "grade", by="arm", missing=False)
    assert "Missing" not in "".join(labels(hidden))
    assert "grade: missing in 1 subject (A: 1)." in hidden.notes
    assert labels(ts.summary(PEOPLE, "grade", missing=True))[-1] == "  Missing"
    for wrong in (3, "", " "):
        with pytest.raises(InputError, match=r"missing=: write the label"):
            ts.summary(PEOPLE, "grade", missing=wrong)


def test_n_already_counts_the_missing_numbers():
    found = ts.summary(PEOPLE, "age", by="arm")
    assert "  Missing" not in labels(found)
    mean = found.stats("mean")
    assert labels(mean) == ["age, mean"]  # a row that nobody asked for does not print
    assert mean.notes == ("age: missing in 1 subject (B: 1).",)
    assert number(mean, "missing", "B")["value"] == 1
    asked = ts.summary(PEOPLE, "age", by="arm", missing=["age"]).stats("mean")
    assert labels(asked) == ["age, mean", "age, missing"]
    assert labels(found.stats("mean, missing")) == ["age, mean, missing"]


def test_missing_does_not_count_who_has_no_row_in_another_table():
    """Two subjects have no laboratory value at all, one an empty one."""
    lab = pd.DataFrame({"id": [1, 2, 5, 6], "x": [1, None, 3, 4]})
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    found = people.summary(lab, "x", missing=True).stats("mean")
    assert row(found, "Missing") == ["1", "0"]


# ---- within=


LAB = pd.DataFrame(
    {
        "id": [1, 2, 5, 6, 1, 2, 5, 1],
        "test": ["K"] * 4 + ["ALT"] * 3 + ["pH"],
        "x": [4.1, 3.9, 4.4, 4.0, 20, 31, 18, 7.2],
        "word": ["low", "low", "high", "low", "neg", "pos", "neg", "neg"],
    }
)


def test_one_row_for_each_block_if_one_statistic_is_asked():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    found = people.summary(LAB, "x", within="test").stats("mean", categories="n")
    assert labels(found)[0] == "ALT"
    assert row(found, "ALT > Mean") == ["25.5", "18.0"]
    assert row(found, "pH > Mean") == ["7.20", "NE"]


def test_the_name_of_one_column_of_numbers_stands_above_its_blocks():
    for words in ({}, {"across": "stats"}):
        found = ts.summary(PEOPLE, {"age": "Age (years)"}, within="sex", **words)
        assert found._board.stub == "Age (years)"
        assert "Age (years)" in str(found)
    two = ts.summary(PEOPLE, ["age", "sex"], within="arm")
    assert two._board.stub == ""  # each has a line of its own


def test_a_test_prints_the_levels_of_its_kind():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    levels = {"word": ["low", "high", "pos", "neg"]}
    found = people.summary(LAB, "word", within="test", levels=levels)
    text = labels(found)
    assert text[text.index("K") :] == ["K", "  word, n (%)", "    low", "    high",
                                       "pH", "  word, n (%)", "    pos",
                                       "    neg"]  # fmt: skip
    # K never holds "pos". ALT and pH are of one kind: both hold "neg"
    # The heading counts the 4 subjects, and 100% does not
    assert set(found.notes) == {
        "4 subjects have no row in the data.",
        "Percentages are based on subjects with a non-missing value.",
    }


def test_parts_of_the_subjects_have_their_own_100_percent():
    found = ts.summary(PEOPLE, ["grade"], by="arm", within="sex")
    assert row(found, "F > grade, n (%) > low") == ["2 (100)", "2 (100)"]
    assert row(found, "M > grade, n (%) > low") == ["0", "0"]


def test_rows_in_no_block_are_named():
    found = ts.summary(PEOPLE, "age", within="grade")
    assert "Excluded: 1 subject with missing grade." in found.notes
    found = ts.summary(PEOPLE, "age", within="grade", levels={"grade": ["low"]})
    assert "Excluded: 3 subjects with another value of grade." in found.notes


def test_the_line_of_missing_values_says_whose_they_are():
    """Alone below "weight, mean (SD)" the word "Missing" could belong to anything."""
    one = ts.summary(PEOPLE, ["sex", "age"], by="arm", missing=True).stats("mean")
    assert labels(one)[-2:] == ["age, mean", "age, missing"]
    assert one.cell("age, missing", "B") == one.cell("Missing", "B") == "1"
    own = ts.summary(PEOPLE, {"age": "Age"}, by="arm", missing="Not known").stats(
        "mean"
    )
    assert labels(own) == ["Age, mean", "Age, Not known"]
    # below a heading it is clear, also with one statistic for a category
    block = ts.summary(PEOPLE, ["age", "grade"], by="arm", missing=True)
    block = block.stats(["mean", "sd"])
    assert labels(block)[:4] == ["age", "  Mean", "  SD", "  Missing"]
    assert labels(block)[-1] == "  Missing"


def test_two_columns_make_blocks_in_blocks():
    found = ts.summary(PEOPLE, "age", within=["arm", "sex"], missing=True).stats("mean")
    assert labels(found) == [
        "A", "  F", "    Mean", "  M", "    Mean",
        "B", "  F", "    Mean", "  M", "    Mean", "    Missing",
    ]  # fmt: skip
    with pytest.raises(InputError, match=r"is listed twice"):
        ts.summary(PEOPLE, "age", within=["arm", "arm"])
    with pytest.raises(InputError, match=r"Did you mean 'arm'"):
        ts.summary(PEOPLE, "age", within="Arm")


def test_two_values_for_a_subject_stop():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    with pytest.raises(InputError, match=r"subject '1' has 3 values. Keep one row"):
        people.summary(LAB, "x")
    twice = pd.concat([LAB, LAB.iloc[[1]]])
    with pytest.raises(InputError, match=r"subject '2' has 2 values \(test = K\)"):
        people.summary(twice, "x", within="test")


# ---- across=


def test_statistics_as_columns():
    found = ts.summary(PEOPLE, ["age", "sex"], by="arm", across="stats").stats(
        ["n", "mean"]
    )
    columns = [c.label for c in found._board.columns]
    assert columns == ["n", "Mean", "n (%)"] * 2
    assert found.cell("age", "A | Mean") == "69.0"
    assert found.cell("F", "B | n (%)") == "2 (50.0)"
    assert found.notes == ()  # "n" already says it
    without = found.stats("mean")
    assert "age: missing in 1 subject (B: 1)." in without.notes
    assert "Missing" not in "".join(labels(without))


def test_levels_as_columns():
    found = ts.summary(PEOPLE, ["grade"], by="arm", across="levels")
    assert [c.label for c in found._board.columns] == ["high", "low"] * 2
    assert found.cell("grade", "A | low") == "2 (66.7)"
    assert "Percentages are based on subjects with a non-missing value." in found.notes
    with pytest.raises(InputError, match=r"needs columns with categories"):
        ts.summary(PEOPLE, ["age"], across="levels")
    with pytest.raises(InputError, match=r"across= must be one of"):
        ts.summary(PEOPLE, ["age"], across="stat")


# ---- more than one cell for a category


def test_a_list_of_cells_makes_a_row_for_each():
    found = ts.summary(PEOPLE, "sex", by="arm").stats(categories=["n", "% (ci)"])
    assert labels(found) == ["sex", "  F", "    n", "    % (95% CI)",
                             "  M", "    n", "    % (95% CI)"]  # fmt: skip
    assert found.cell("F > % (95% CI)", "A") == "50.0 (15.0, 85.0)"
    assert "95% CI for percentages: Wilson." in found.notes


# ---- no list of columns


def test_every_column_that_makes_sense():
    frame = PEOPLE.assign(
        name=[*"abcdefgh"], empty=None, gradeN=[1, 2, 1, None, 1, 1, 2, 2],
        site=[1, 1, 1, 2, 2, 2, 3, 3], siteN=[1, 2, 3, 4, 5, 6, 7, 8],
    )  # fmt: skip
    found = ts.summary(frame, by="arm", id="id")
    shown = [r.label for r in found._board.rows if r.indent == 0]
    assert shown == ["age", "weight", "sex, n (%)", "grade, n (%)", "smoker, n (%)",
                     "site", "siteN"]  # fmt: skip
    assert "Not summarized (nearly all values differ): name." in found.notes
    assert "Not summarized (no values): empty." in found.notes


@pytest.mark.parametrize("name", ["patient", "Subject", "personId", "patient_no", "ID"])
def test_the_numbers_of_the_patients_are_no_measurement(name):
    frame = PEOPLE.drop(columns="id").assign(**{name: [1015, 1023, *range(40, 46)]})
    found = ts.summary(frame, by="arm")
    assert name not in " ".join(labels(found))
    assert f"(nearly all values differ): {name}." in found.notes[0]
    assert ts.summary(frame, [name], by="arm").cell("Min, Max", "A")  # asked for


def test_a_number_that_only_counts_the_rows_is_no_measurement():
    size = [31, 25, 47, 12, 58, 33, 29, 41, 36, 22, 19, 44]
    frame = pd.DataFrame(
        {"mother": range(1, 13), "patient weight": size, "fluid": size}
    )
    found = ts.summary(frame)
    assert [r.label for r in found._board.rows if r.indent == 0] == [
        "patient weight", "fluid",
    ]  # fmt: skip
    twice = pd.DataFrame({"patient": [1, 1, 2, 2], "day": [1, 2, 1, 2]})
    assert "patient" in " ".join(labels(ts.summary(twice)))


@pytest.mark.parametrize(
    ("call", "say"),
    [
        (lambda: ts.summary(PEOPLE, "agee"), "Did you mean 'age'"),
        (lambda: ts.summary(PEOPLE, PEOPLE), "names of columns here, not a table"),
        (lambda: ts.summary(PEOPLE, []), "Name at least one column"),
        (lambda: ts.summary(PEOPLE, flags={"Old": ">=70"}), "write your text first"),
        (lambda: ts.summary(PEOPLE, "age", confidence=95), "confidence"),
    ],
)
def test_wrong_calls_stop(call, say):
    with pytest.raises(InputError, match=say):
        call()


def test_a_category_with_too_many_values_stops():
    names = pd.DataFrame({"x": [f"name {i}" for i in range(60)]})
    with pytest.raises(InputError, match=r"60 different values.*ts.counts"):
        ts.summary(names, "x")
    found = ts.summary(names, "x", levels={"x": ["name 1", "name 2"]})
    assert found.notes[0].startswith("Not shown: 58 subjects with another value of x (")


# ---- pandas and Polars, and other names


def test_polars_gives_the_same_table_and_the_same_numbers():
    words = {"by": "arm", "total": True, "flags": {"Old": {"age": ">70"}}}
    columns = ["age", "weight", "sex", "grade", "smoker"]
    a = ts.summary(PEOPLE, columns, **words)
    a_numbers, a_frame = a.numbers, a.frame
    b = ts.summary(pl.from_pandas(PEOPLE), columns, **words)
    assert str(a) == str(b)
    assert isinstance(b.numbers, pl.DataFrame) and isinstance(b.frame, pl.DataFrame)
    assert a_frame.to_numpy().tolist() == [[*r] for r in b.frame.rows()]
    have = [[None if v != v else v for v in r] for r in a_numbers.to_numpy().tolist()]
    assert have == [[*r] for r in b.numbers.rows()]


def test_two_categories_for_a_subject_stop_but_flags_count_once():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    with pytest.raises(InputError, match=r"group: subject '1' has 3 values"):
        people.summary(EVENTS, "group")
    found = people.summary(EVENTS, flags={"Skin": {"group": "Skin"}})
    found = found.stats(categories="n/N [events]")
    assert row(found, "Skin, n/N [events]") == ["2/3 [3]", "2/3 [2]"]


def test_a_condition_for_nobody_still_prints_a_table():
    with pytest.warns(SummaryWarning, match=r"so the count is 0"):
        found = ts.summary(PEOPLE, "sex", where={"grade": "none"})
    assert "N = 0" in str(found)


def test_a_block_that_the_data_do_not_have_is_not_printed():
    """Potassium was never measured in week 4."""
    lab = pd.DataFrame(
        {
            "test": ["ALT", "ALT", "K"],
            "week": ["Week 2", "Week 4", "Week 2"],
            "value": [10, 12, 4],
        }
    )
    found = ts.summary(lab, "value", within=["test", "week"]).stats("mean")
    texts = [text.strip() for text in labels(found)]
    assert texts == ["ALT", "Week 2", "Mean", "Week 4", "Mean", "K", "Week 2", "Mean"]
