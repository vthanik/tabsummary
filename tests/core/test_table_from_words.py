"""What a table says, and what it refuses: words that once did nothing, or half of it.

Nothing here comes from outside: each case is a small table whose answer can be read off
the data.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import only_page, row, stops

import tabsummary as ts

THREE = pd.DataFrame(
    {
        "g": [*"AAAABBBBCCCC"],
        "sex": [*"FMFMFMFMFMFM"],
        "x": [1.0, 2, 3, 5, 2, 4, 6, 7, 4, 6, 7, 9],
        "days": [5, 8, 3, 9, 4, 7, 2, 6, 1, 5, 3, 2],
        "died": [1, 0, 1, 1, 1, 1, 0, 1, 1, 1, 1, 0],
    }
)
TWO = THREE[THREE["g"] != "C"]


def table(data: pd.DataFrame = TWO, **words: Any) -> Any:
    return ts.table(data, one_row_per_subject=True, columns="g", **words)


def means(stats: Any = "mean") -> Any:
    return table().add_summary("x", stats=stats)


def times(data: pd.DataFrame) -> Any:
    made = table(data).add_survival(time="days", time_unit="days", event={"died": 1})
    return only_page(made.add_comparison("hazard ratio (ci)", reference="A"))


# ---- a test of your own


@pytest.mark.parametrize("result", [None, "x", 1.5, -0.1, (1.2, 0.3)], ids=str)
def test_an_own_test_must_return_a_p_value(result: Any) -> None:
    made = means()
    stops(
        lambda: made.add_comparison("p-value", tests=lambda *_: result),
        "between 0 and 1", "pvalue",
    )  # fmt: skip


@pytest.mark.parametrize(
    ("result", "prints"),
    [
        (0.04, "0.040"), (float("nan"), "NE"),
        (1.0000000000000002, ">0.999"), (-1e-17, "<0.001"),  # an end, by rounding
    ],
)  # fmt: skip
def test_the_p_value_of_an_own_test(result: float, prints: str) -> None:
    made = means().add_comparison("p-value", tests=lambda *_: result)
    assert row(only_page(made), "x")[-1] == prints


# ---- statistics


def test_an_own_function() -> None:
    """The range by hand: 1 to 5 and 2 to 7."""
    made = means({"Range": lambda x: x.max() - x.min()})
    assert [float(c) for c in row(only_page(made), "Range")] == [4, 5]
    made = means({"Two": lambda x: [1, 2]})
    stops(lambda: made, "one number", r"\[1, 2\]")


def test_an_own_function_with_nobody_is_not_called() -> None:
    data = TWO.assign(x=TWO["x"].where(TWO["g"] == "B"))
    made = table(data).add_summary("x", stats={"First": lambda x: x[0]})
    cells = row(only_page(made), "First")
    assert cells[0] == "NE" and float(cells[1]) == 2


@pytest.mark.parametrize("word", ["cv", "se", "iqr", "min"])
def test_no_interval_behind_a_statistic_without_one(word: str) -> None:
    stops(lambda: means(f"{word} (ci)"), "has no confidence interval")


def test_a_statistic_outside_the_braces_stops() -> None:
    stops(lambda: means("{mean:.1f} (sd)"), "printed as it stands", r"\{sd\}")


@pytest.mark.parametrize(
    ("said", "meant"),
    [
        ("event free", "event-free"), ("geomean", "geometric mean"),
        ("geo mean", "geometric mean"), ("geometric-mean (ci)", "geometric mean"),
    ],
)  # fmt: skip
def test_a_word_that_is_nearly_right(said: str, meant: str) -> None:
    """ "event free" got the hint "event rate" once, which is another statistic."""
    stops(lambda: means(said), f"Did you mean '{meant}'")


def test_cv_behind_a_geometric_mean_is_the_geometric_one() -> None:
    page = only_page(means(["geometric mean (cv)", "geometric mean (geometric cv)"]))
    first, second = [cells for _, cells in page.rows if any(cells)]
    assert first == second
    plain = only_page(means("mean (cv)")).rows[-1][1]
    assert plain[0].split("(")[1] != first[0].split("(")[1]


@pytest.mark.parametrize(
    ("precision", "want"),
    [(None, "4 (100)"), (".1f", "4 (100.0)"), (".1%", "4 (100.0%)"),
     (".0%", "4 (100%)")],
)  # fmt: skip
def test_what_you_write_is_what_prints_also_for_100_percent(
    precision: str | None, want: str
) -> None:
    made = table(TWO.assign(alive="yes")).add_count("alive")
    made = made if precision is None else made.precision(percent=precision)
    assert row(only_page(made), "yes") == [want, want]


# ---- notes


def test_no_event_in_a_treatment_names_the_treatment() -> None:
    page = times(TWO.assign(died=[0, 0, 0, 0, 1, 1, 0, 1]))
    assert "Hazard ratio not estimable: no events in A." in page.notes


def test_one_cox_model_for_each_pair_of_treatments_is_said() -> None:
    said = "Hazard ratio: Cox model, Efron method for ties, Wald interval"
    more = "; separate model for each pair of groups"
    for data, want in ((THREE, f"{said}{more}."), (TWO, f"{said}.")):
        about = [x for x in times(data).notes if x.startswith("Hazard ratio:")]
        assert about == [want]  # one note, as below the figure


def test_a_row_of_nobody_has_no_odds_ratio() -> None:
    made = table().add_count(rows={"Ill": {"x": ">100"}})
    page = only_page(made.add_comparison("odds ratio (ci)", reference="A"))
    said = "Ill: in both groups, none or all of the subjects have the event."
    assert said in page.notes
    assert row(page, "Ill")[-1] == "NE"


# ---- what stops


def test_an_empty_cell_cannot_be_the_event() -> None:
    made = table()
    stops(
        lambda: made.add_survival(time="days", time_unit="days", event={"died": None}),
        "an empty cell cannot be the event",
    )


def test_an_event_column_with_y_and_nothing_stops() -> None:
    """Nobody can know whether empty means no event or not known."""
    data = TWO.assign(died=["Y", None] * 4)
    stops(
        lambda: table(data).add_survival(
            time="days", time_unit="days", event={"died": "Y"}
        ),
        "4 with an empty cell", "fill the variable",
    )  # fmt: skip


def test_ranks_for_yes_or_no_name_the_tests_that_fit() -> None:
    made = table().add_count(rows={"Woman": {"sex": "F"}})
    stops(
        lambda: made.add_comparison("p-value", tests="wilcoxon"), "chi-square", "fisher"
    )


def test_medians_in_strata_name_what_works() -> None:
    made = means("median")
    stops(
        lambda: made.add_comparison("median difference (ci)", reference="A",
        strata="sex"),
        "medians cannot be compared with strata=", "wilcoxon",
    )  # fmt: skip


def test_the_same_subjects_in_both_columns_ask_for_a_paired_test() -> None:
    twice = pd.DataFrame({"id": [1, 2, 3] * 2, "g": [*"AAABBB"],
                          "x": [1, 2, 4, 3, 5, 6]})  # fmt: skip
    made = ts.table(twice, id="id", columns="g").add_summary("x", stats="mean")
    stops(lambda: made.add_comparison("p-value"), "paired t test", "crossover=True")
    study = ts.subject_data(twice, id="id", by="g", crossover=True)
    made = study.table().add_summary("x", stats="mean")
    made = made.add_comparison("difference (ci)", reference="A", tests="paired t test")
    assert only_page(made).rows[0][1][-1] == "2.3 (0.9, 3.8)"  # 2, 3 and 2 by hand


def test_a_warning_about_the_data_comes_once_for_a_table() -> None:
    """The step reads the column, and the table reads it again when it prints."""
    people = pd.DataFrame({"id": range(3), "start": ["2023-05-04", "2023", "2024-01"]})
    late = {"start": ">2023-06-01"}
    first = ts.table(people, id="id")
    for _ in range(2):  # another table says it again
        with pytest.warns(ts.SummaryWarning, match="only a part of a date") as said:
            _ = first.add_count(rows="late", where=late).add_count(
                rows="later", where=late
            ).pages  # fmt: skip
        assert len(said) == 1


def test_an_own_function_that_returns_a_list_names_our_word() -> None:
    people = pd.DataFrame({"id": range(3), "x": range(3)})
    made = ts.table(people, id="id").add_summary("x", stats={"a": lambda x: [1, 2]})
    with pytest.raises(ts.InputError, match=r"^stats=: your function '<lambda>' must"):
        _ = made.pages


@pytest.mark.parametrize(
    ("levels", "said"),
    [
        ({"sex": []}, "the list for sex is empty"),
        ({"sex": ["F", "F"]}, "'F' is listed twice for sex"),
        ({"sex": {"young": "<30", "old": ">=30"}}, "needs a numeric variable"),
    ],
)
def test_lists_of_levels_that_cannot_be_meant(levels: Any, said: str) -> None:
    people = pd.DataFrame({"id": range(4), "sex": [*"FMMF"]})
    with pytest.raises(ts.InputError, match=said):
        _ = ts.table(people, id="id", levels=levels).add_count("sex").pages


def test_a_limit_leaves_out_what_is_no_date_and_says_so() -> None:
    """After 2023-06-01: one date. 30 February does not exist, and 2023 is a part."""
    start = ["2023-05-04", "2024-01-15", "2023", "2023-02-30"]
    people = pd.DataFrame({"id": range(4), "start": start})
    table = ts.table(people, id="id")
    with pytest.warns(ts.SummaryWarning) as found:
        table = table.add_count(rows="Late", where={"start": ">=2023-06-01"})
        assert row(only_page(table), "Late") == ["1 (25.0)"]
    said = " ".join(str(one.message) for one in found)
    assert "1 value of start is no valid date ('2023-02-30') and is excluded" in said
    assert "only a part of a date ('2023')" in said
