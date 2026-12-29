"""``.stats()`` and ``.precision()``: the last step wins, and nothing that is written
is ignored in silence."""

import warnings

import pandas as pd
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabular_summary as ts
from tabular_summary import InputError, SummaryWarning

LAB = pd.DataFrame(
    {
        "id": [1, 2, 3, 4] * 2,
        "code": ["K"] * 4 + ["ALT"] * 4,
        "name": ["Potassium"] * 4 + ["Alanine"] * 4,
        "value": [4.1, 3.9, 4.4, 4.0, 20, 31, 18, 25],
        "digits": [2] * 4 + [1] * 4,
        "arm": ["A", "A", "B", "B"] * 2,
    }
)


def table(columns=("age", "weight", "sex"), **words):
    return ts.summary(PEOPLE, list(columns), by="arm", **words)


def lab():
    return ts.summary(LAB, "value", by="arm", within="name", id="id")


# ---- .stats()


def test_a_dictionary_names_columns():
    found = table().stats({"age": "mean", "weight": "median (min, max)", "sex": "n"})
    assert labels(found) == [
        "age, mean", "age, missing", "weight, median (min, max)", "sex, n", "  F",
        "  M",
    ]  # fmt: skip
    assert row(found, "F") == ["2", "2"]


def test_a_dictionary_in_a_dictionary_names_values():
    found = lab().stats("mean").stats({"code": {"K": "median"}})
    assert labels(found) == ["Alanine", "  Mean", "Potassium", "  Median"]


def test_the_printed_name_of_a_block_works_too():
    found = lab().stats("mean").stats({"name": {"Potassium": "median"}})
    assert labels(found)[-1] == "  Median"


def test_two_levels_of_a_dictionary_reach_one_column_of_one_test():
    found = lab().stats({"code": {"K": {"value": "max"}}})
    assert labels(found)[-1] == "  Max"
    assert "  Mean (SD)" in labels(found)


def test_the_last_step_wins():
    first = table(["age"]).stats("mean")
    assert labels(first.stats("median"))[0] == "age, median"
    assert labels(first.stats("median").stats("mean"))[0] == "age, mean"


def test_a_step_changes_only_what_it_names():
    found = table().stats({"age": "mean"})
    assert "  n" in labels(found)  # weight keeps its rows
    assert row(found, "F") == ["2 (50.0)", "2 (50.0)"]


def test_a_step_after_one_table_leaves_the_others():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    first = people.summary(["age"])
    before = str(first)
    first.stats("median").precision(median=".3f")
    people.stats("mean")
    assert str(first) == before
    assert str(people.summary(["age"])) == before


def test_steps_of_subject_data_reach_every_table():
    people = ts.subject_data(PEOPLE, id="id", by="arm").stats("mean", categories="n")
    assert labels(people.summary(["age"]))[0] == "age, mean"
    assert people.counts(EVENTS, "term").cell("Rash", "A") == "1"
    assert people.summary(["age"]).stats("median").cell("age, median", "B") == "68.0"


def test_the_general_rule_after_the_exception_warns():
    chain = table().stats({"age": "mean"})
    with pytest.warns(SummaryWarning, match="replaces it"):
        found = chain.stats("median")
    assert labels(found)[0] == "age, median"
    chain = table().precision({"age": ".3f"})
    with pytest.warns(SummaryWarning, match="replaces it"):
        chain.precision(".1f")


def test_the_exception_after_the_general_rule_does_not_warn():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        found = table().stats("median").stats({"age": "mean"})
    assert labels(found)[0] == "age, mean"


def test_a_warning_points_at_the_line_of_the_user():
    with pytest.warns(SummaryWarning) as seen:
        table().stats({"age": "mean"}).stats("median")
    assert seen[0].filename == __file__


def test_zero_and_no_value():
    one = PEOPLE[PEOPLE["id"].isin([1, 5, 6])]
    found = ts.summary(one, ["age", "sex"], by="arm")
    assert found.cell("Mean (SD)", "A") == "60.0 (NE)"
    assert found.stats(no_value="-").cell("Mean (SD)", "A") == "60.0 (-)"
    counts = ts.summary(PEOPLE, flags={"Old": {"age": ">=81"}}, by="arm")
    assert counts.cell("Old, n (%)", "B") == "0"
    assert counts.stats(zero="0 (0.0)").cell("Old, n (%)", "B") == "0 (0.0)"
    assert counts.stats(categories="n/N (%)").cell("Old, n/N (%)", "B") == "0/3"


def test_own_text_and_own_name_of_a_row():
    found = table(["age"]).stats("Average (SD): {mean:.2f} [{sd:.1f}]")
    assert found.cell("age, Average (SD)", "A") == "69.00 [9.0]"


def test_an_own_function():
    def spread(x):
        return x.max() - x.min()

    found = table(["age"]).stats([spread, lambda x: "text", lambda x: None])
    assert labels(found)[1:4] == ["  Spread", "  Own", "  Own"]
    assert found.cell("Spread", "A") == "21.0"
    assert table(["age"]).stats(spread).precision(".2f").cell("age, Spread", "A") == (
        "21.00"
    )
    with pytest.raises(InputError, match="must give one number"):
        table(["age"]).stats(lambda x: [1, 2])


def test_an_own_function_with_nobody_is_not_called():
    empty = PEOPLE.assign(age=[None] * 4 + [1, 2, 3, 4])
    found = ts.summary(empty, "age", by="arm").stats(lambda x: x[0])
    assert found.cell("age, Own", "A") == "NE"


# ---- .precision()


def test_a_word_is_a_statistic_and_a_dictionary_is_the_data():
    found = table(["age", "weight"]).stats("mean (sd)")
    assert row(found, "age, mean (SD)") == ["69.0 (8.98)", "67.0 (4.58)"]
    assert found.precision(sd=".1f").cell("age, mean (SD)", "A") == "69.0 (9.0)"
    only = found.precision({"weight": ".3f"})
    assert only.cell("weight, mean (SD)", "A") == "69.463 (8.487)"
    assert only.cell("age, mean (SD)", "A") == "69.0 (8.98)"


def test_a_precision_for_one_test():
    found = lab().stats("mean (sd)")
    assert found.cell("Potassium > Mean (SD)", "A") == "4.00 (0.141)"
    assert found.cell("Alanine > Mean (SD)", "A") == "25.5 (7.78)"
    k = found.precision({"code": {"K": ".1f"}})
    assert k.cell("Potassium > Mean (SD)", "A") == "4.0 (0.1)"
    assert k.cell("Alanine > Mean (SD)", "A") == "25.5 (7.78)"


def test_all_measured_numbers_but_not_counts():
    found = table().stats(["n", "mean"]).precision(".3g")
    assert found.cell("age > n", "A") == "4"
    assert found.cell("weight > Mean", "A") == "69.5"
    assert found.cell("F", "A") == "2 (50.0)"


def test_decimals_that_the_user_knows():
    found = table(["weight"]).stats("mean (sd), min")
    assert found.cell("weight, mean (SD), min", "A") == "69.5 (8.49), 60.5"
    label = "weight, mean (SD), min"
    assert found.precision(data=1).cell(label, "A") == "69.46 (8.487), 60.5"
    assert found.precision(data={"weight": 2}).cell(label, "A") == (
        "69.463 (8.4866), 60.50"
    )
    said = found.precision(mean="data+1", sd="data+2")
    assert said.cell(label, "A") == "69.463 (8.4866), 60.5"  # no limit of 3 digits


def test_decimals_for_one_test_and_from_a_column():
    found = lab().stats("mean")
    by_code = found.precision(data={"code": {"K": 0}})
    assert by_code.cell("Potassium > Mean", "A") == "4.0"
    assert by_code.cell("Alanine > Mean", "A") == "25.5"
    from_column = found.precision(data="digits")
    assert from_column.cell("Potassium > Mean", "A") == "4.000"
    assert from_column.cell("Alanine > Mean", "A") == "25.50"


def test_the_interval_has_its_own_word():
    found = table(["age"]).stats("mean (ci)").precision(ci=".0f")
    assert found.cell("age, mean (95% CI)", "A") == "69.0 (55, 83)"


def test_percents():
    found = table(["sex"])
    for text, want in ((".1f", "2 (50.0)"), (".1%", "2 (50.0%)"), (".0%", "2 (50%)")):
        assert found.precision(percent=text).cell("F", "A") == want
    assert found.precision({"sex": ".0%"}).cell("F", "A") == "2 (50%)"


@pytest.mark.parametrize(
    ("general", "special", "want"),
    [("ratio", "risk_ratio", "1.000"), ("risk_ratio", "ratio", "1.000")],
)
def test_ratios_from_general_to_special(general, special, want):
    found = (
        table(["sex"])
        .compare("A", "risk ratio")
        .precision(**{general: ".1f", special: ".3f"})
    )
    words = {general: ".1f", special: ".3f"}
    assert found.cell("F", found._board.columns[-1].key) == (
        "1.000" if words["risk_ratio"] == ".3f" else "1.0"
    )


# ---- what stops


@pytest.mark.parametrize(
    ("step", "say"),
    [
        (lambda t: t.stats(), "say what stands in the cells"),
        (lambda t: t.stats({}), "says nothing"),
        (lambda t: t.stats({"age": {}}), "says nothing"),
        (lambda t: t.stats("n (%)"), r"Write .stats\(categories='n \(%\)'\)"),
        (lambda t: t.stats(categories="mean"), "needs numbers"),
        (lambda t: t.stats(categories=len), "gets numbers"),
        (lambda t: t.stats(zero=0), "must be a text"),
        (lambda t: t.stats({"agee": "mean"}), "Did you mean 'age'"),
        (lambda t: t.stats({"F": "n"}), r"value of sex: write \{'sex': \{'F'"),
        (lambda t: t.stats({"sex": {"X": "n"}}), "sex never holds 'X'"),
        (lambda t: t.stats({"sex": "mean"}), "has categories"),
        (lambda t: t.stats({"sex": len}), "needs numbers"),
        (lambda t: t.stats({"age": "n (%)"}), "a column of numbers"),
        (lambda t: t.precision(), "say how exact"),
        (lambda t: t.precision({}), "says nothing"),
        (lambda t: t.precision(age=".1f"), r"For a column of your data write \{'age'"),
        (lambda t: t.precision({"weight": 2}), r"Write '.2f' for 2 decimals"),
        (lambda t: t.precision(mean="2 digits"), "is not a precision"),
        (lambda t: t.precision({"age": ".1f"}, sd=".2f"), "write two steps"),
        (lambda t: t.precision(n=".1f"), "whole number"),
        (lambda t: t.precision(percent="data+1"), "does not come from the decimals"),
        (lambda t: t.precision(p="data+1"), "does not come from the decimals"),
        (lambda t: t.precision(data=-1), "not a number of decimals"),
        (lambda t: t.precision(data=True), "not a number of decimals"),
        (lambda t: t.precision(data={"age": "x"}), "not a number of decimals"),
        (lambda t: t.precision(data="agee"), "Did you mean 'age'"),
        (lambda t: t.precision(data={"agee": 1}), "Did you mean 'age'"),
        (lambda t: t.stats("{mean:.1f}").precision(mean=".2f"), r"fixed at .1f"),
        (lambda t: t.stats("{mean:.1f}").precision(".2f"), "Change it there"),
        (lambda t: t.stats({"age": "{mean:.1f}"}).precision({"age": ".2f"}),
         "Change it there"),
        (lambda t: t.stats("{mean:.1f} ({ci:.2f})").precision(ci=".1f"),
         "fixed at .2f"),
    ],
)  # fmt: skip
def test_what_does_not_fit_stops_with_help(step, say):
    with pytest.raises(InputError, match=say):
        step(table())


def test_a_later_cell_without_digits_can_be_changed_again():
    found = table(["age"]).stats("{mean:.1f}").stats("mean").precision(mean=".3f")
    assert found.cell("age, mean", "A") == "69.000"


@pytest.mark.parametrize(
    "step",
    [
        lambda t: t.stats({"weight": "mean"}),  # a column that is not in this table
        lambda t: t.precision({"weight": ".2f"}),
        lambda t: t.stats({"sex": {"F": "n"}}),  # no row is for women alone
        lambda t: t.stats(categories="n"),
    ],
)
def test_a_step_that_changes_nothing_says_so(step):
    with pytest.warns(SummaryWarning, match="changes nothing"):
        step(table(["age"]))


def test_a_general_step_on_counts_says_that_it_does_nothing():
    found = ts.summary(PEOPLE, "sex", by="arm")
    with pytest.warns(SummaryWarning, match="no measured numbers"):
        found.precision(".3g")
    with pytest.warns(SummaryWarning, match="no columns of numbers"):
        found.stats("mean")


def test_a_house_style_may_name_columns_of_other_tables():
    people = ts.subject_data(PEOPLE, id="id", by="arm").stats({"grade": "n"})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert labels(people.summary(["age"]))[0] == "age"


def test_pipe_gives_the_table_to_a_function():
    def style(tables, digits):
        return tables.stats("mean").precision(mean=digits)

    people = ts.subject_data(PEOPLE, id="id", by="arm").pipe(style, ".2f")
    assert people.summary(["age"]).cell("age, mean", "A") == "69.00"


def test_a_cell_that_was_written_again_has_no_fixed_digits_left():
    found = ts.summary(PEOPLE, "age").stats({"age": "{mean:.1f}"})
    found = found.stats({"age": "mean"}).precision(mean=".3f")
    assert row(found, "age, mean") == ["68.143"]


def test_a_difference_prints_as_exact_as_the_percents_and_means_beside_it():
    people = PEOPLE.assign(age=[60.0 + i for i in range(len(PEOPLE))])
    both = ts.summary(people, ["sex", "age"], by="arm").stats("mean").compare("A")

    def texts(table):
        rows = table.numbers
        return [
            t for t, m in zip(rows["text"], rows["statistic"], strict=True)
            if m == "difference"
        ]  # fmt: skip

    whole = texts(both.precision(percent=".0%", mean=".3f"))
    assert all("." not in t and "%" not in t for t in whole[:-1])
    assert len(whole[-1].split(".")[1]) == 3
    own = texts(both.precision(percent=".0%").precision(difference=".2f"))
    assert all(len(t.split(".")[1]) == 2 for t in own)
    later = texts(both.precision(difference=".2f").precision(percent=".0%"))
    assert all(len(t.split(".")[1]) == 2 for t in later[:-1])


@pytest.mark.parametrize("wrong", [75, -1, 1.5])
def test_a_column_of_decimals_holds_decimals(wrong):
    data = PEOPLE.assign(d=wrong)
    with pytest.raises(ts.InputError, match="whole number from 0 to 12"):
        str(ts.summary(data, "age", by="arm").precision(data="d"))


@pytest.mark.parametrize(
    "step",
    [
        lambda t: t.precision(mean=".1%"),
        lambda t: t.precision(".1%"),
        lambda t: t.precision({"age": ".1%"}),
        lambda t: t.stats("mean (ci)").precision(ci="xx.x%"),
        lambda t: t.stats("{mean:.0%}"),
        lambda t: t.compare("A").precision(difference=".1%"),
    ],
)
def test_the_percent_sign_is_only_for_percents(step):
    with pytest.raises(ts.InputError, match=r"is no percent, .* Write '"):
        str(step(ts.summary(PEOPLE, "age", by="arm")))


def test_the_percent_sign_stays_where_it_fits():
    table = ts.summary(PEOPLE, "sex", by="arm").compare("A")
    shown = str(table.precision(percent=".1%", ci=".1%", difference=".1%"))
    assert "50.0%" in shown
    numbers = ts.summary(PEOPLE, "age", by="arm").stats("cv")
    assert "%" in row(numbers.precision(cv=".1%"), "age, CV %")[0]


def test_a_column_as_a_word_gets_no_useless_guess():
    with pytest.raises(ts.InputError) as found:
        ts.summary(PEOPLE, "age").precision(AGE=".2f")
    assert str(found.value).endswith("write {'AGE': ...}.")
    with pytest.raises(ts.InputError) as found:
        ts.summary(PEOPLE, "age").precision(age=".2f")
    assert "Did you mean" not in str(found.value)
    with pytest.raises(ts.InputError, match="Did you mean 'mean'"):
        ts.summary(PEOPLE, "age").precision(maen=".2f")


def test_one_limit_of_an_interval_says_what_it_belongs_to():
    table = ts.summary(PEOPLE, "weight", by="arm")
    assert labels(table.stats("mean ci low")) == ["weight, mean 95% CI low"]
    assert labels(table.stats(["mean ci low", "mean ci high"])) == [
        "weight", "  Mean 95% CI low", "  Mean 95% CI high",
    ]  # fmt: skip
    assert labels(table.stats(["mean", "mean ci", "mean ci low"])) == [
        "weight", "  Mean", "    95% CI", "    95% CI low",
    ]  # fmt: skip
    assert labels(table.stats(["mean", "median", "mean ci low"]))[-1] == (
        "  Mean 95% CI low"
    )
