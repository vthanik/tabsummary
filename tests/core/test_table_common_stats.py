"""``count_stats=`` and ``summary_stats=``: the statistics of all steps, said once.

Counted by hand from ``table_data.py``. Events: S01 3, S02 1, S03 2, S04 1 | S05 2,
S06 1, S07 2, S08 2. Rash: S01 twice | S05 once, S08 twice.
"""

from typing import Any

import pytest
from table_data import EVENTS, SUBJECTS, only_page, row, safety, stops

import tabsummary as ts

ANY = "Any event"
OFTEN = "n (%) [events]"
TIME: dict[str, Any] = {"count": "subjects", "time": "age", "time_unit": "days"}


def events(**words: Any) -> Any:
    return safety().table(EVENTS, **words)


def study(**words: Any) -> Any:
    own: dict[str, Any] = {"id": "id", "by": "arm", "where": {"safe": "Y"}}
    own["levels"] = {"arm": ["Placebo", "Drug"]}
    return ts.subject_data(SUBJECTS, **own, **words)


def test_all_counts_have_it() -> None:
    table = events(count_stats=OFTEN).add_count(rows=ANY)
    page = only_page(table.add_count("term", label=False))
    assert row(page, ANY) == ["4 (100) [7]", "4 (80.0) [7]"]
    assert row(page, "Rash") == ["1 (25.0) [2]", "2 (40.0) [3]"]


def test_stats_of_a_step_replace_it() -> None:
    table = events(count_stats=["n", "events"]).add_count(rows=ANY)
    page = only_page(table.add_count(rows="Serious", where={"serious": "Y"}, stats="n"))
    assert [cells for _, cells in page.rows if cells != ["", ""]] == [
        ["4", "4"], ["7", "7"], ["1", "1"],
    ]  # fmt: skip


def test_all_summaries_have_it() -> None:
    table = safety().table(summary_stats=["n", "mean"]).add_summary("age")
    page = only_page(table.add_summary("weight", stats="n"))
    assert page.rows[1:3] == [("n", ["4", "5"]), ("Mean", ["69.0", "66.0"])]
    assert page.rows[-1][1] == ["4", "4"]


def test_it_prints_what_the_same_words_in_each_step_print() -> None:
    said = events().add_count(rows=ANY, stats=OFTEN)
    said = said.add_count("term", inside="class", stats=OFTEN, sort="frequency")
    once = events(count_stats=OFTEN).add_count(rows=ANY)
    once = once.add_count("term", inside="class", sort="frequency")
    assert str(once) == str(said)


def test_add_all_has_both() -> None:
    table = safety().table(count_stats="n", summary_stats="median")
    page = only_page(table.add_all("age", "sex"))
    assert page.rows[0][1] == ["67.5", "68.0"]
    assert row(page, "F") == ["2", "3"]


def test_the_study_says_it_for_all_tables_and_the_table_wins() -> None:
    safe = study(count_stats=OFTEN, summary_stats="mean")
    page = only_page(safe.table(EVENTS).add_count(rows=ANY))
    assert page.rows == [(ANY, ["4 (100) [7]", "4 (80.0) [7]"])]
    page = only_page(safe.table(EVENTS, count_stats="n").add_count(rows=ANY))
    assert page.rows == [(ANY, ["4", "4"])]
    page = only_page(safe.table().add_summary("age"))
    assert page.rows == [("age", ["69.0", "66.0"])]


def test_one_data_frame_has_the_words_too() -> None:
    data = SUBJECTS[SUBJECTS["safe"] == "Y"]
    table = ts.table(data, id="id", columns="arm", count_stats="n")
    assert row(only_page(table.add_count("sex")), "F") == ["3", "2"]  # Drug first


@pytest.mark.parametrize(
    "word, wrong, says",
    [
        ("count_stats", "mean (sd)", "summary_stats="),
        ("count_stats", ["n", "median"], "summary_stats="),
        ("count_stats", "rate", "add_rate"),
        ("summary_stats", "n (%)", "count_stats="),
        ("summary_stats", ["mean", "events"], "count_stats="),
        ("summary_stats", "rate", "add_rate"),
        ("summary_stats", "meen", "mean"),
    ],
    ids=str,
)
def test_a_statistic_of_the_wrong_kind_stops(word: str, wrong: Any, says: str) -> None:
    said = {word: wrong}
    stops(lambda: safety().table(**said), rf"{word}=", says)
    stops(lambda: study(**said), rf"{word}=", says)


def test_a_word_of_the_table_that_no_step_uses_stops() -> None:
    table = safety().table(summary_stats="mean").add_count("sex")
    stops(lambda: table, "summary_stats=", "no step", "add_summary")
    table = events(count_stats=OFTEN).add_rate(rows=ANY, **TIME)
    stops(lambda: table, "count_stats=", "no step", "add_count")
    table = safety().table(count_stats="n").add_count("sex", stats="%")
    stops(lambda: table, "count_stats=", "no step")


def test_the_word_of_the_study_need_not_be_used() -> None:
    assert only_page(study(summary_stats="mean").table().add_count("sex")).rows


def test_in_concat_one_of_the_blocks_must_use_it() -> None:
    table = safety().table(count_stats="n", summary_stats="mean")
    made = ts.concat([table.add_count("sex"), table.add_summary("age")])
    assert row(only_page(made), "F") == ["2", "3"]
    stops(lambda: ts.concat([table.add_count("sex")]), "summary_stats=", "no step")
    other = safety().table(summary_stats="mean").add_count("sex")
    stops(
        lambda: ts.concat([table.add_summary("age"), table.add_count("sex"), other]),
        "summary_stats=", "no step",
    )  # fmt: skip


def _rows(table: Any) -> Any:
    return only_page(table).rows


@pytest.mark.parametrize("make", [
    lambda **words: study().table(**words), lambda **words: study(**words).table(),
])  # fmt: skip
def test_a_pattern_names_variables_as_in_a_step(make: Any) -> None:
    by_name = {"ag*": ["n", "mean"]}
    short = make(summary_stats=by_name).add_summary("age", "weight")
    long = study().table().add_summary("age", "weight", stats=by_name)
    assert _rows(short) == _rows(long)
    assert not any("*" in label for label, _ in _rows(short))
    by_name = {"se*": "n", "ra*": "n/N"}
    short = make(count_stats=by_name).add_count("sex", "race", "region")
    long = study().table().add_count("sex", "race", "region", stats=by_name)
    assert _rows(short) == _rows(long)
    one = make(count_stats=by_name).add_count("sex").add_count("region")
    alone = study().table().add_count("sex", stats="n").add_count("region")
    assert _rows(one) == _rows(alone)
    any_ = make(count_stats=by_name).add_count(rows="Any")
    assert _rows(any_) == _rows(study().table().add_count(rows="Any"))


def test_inside_a_class_the_variable_itself_has_the_statistics() -> None:
    short = events(count_stats={"ter*": "n"}).add_count("term", inside="class")
    assert _rows(short) == _rows(events().add_count("term", inside="class", stats="n"))


def test_add_all_takes_patterns_of_the_table() -> None:
    short = study().table(summary_stats={"ag*": "median"}).add_all("age", "weight")
    long = study().table().add_all("age", "weight", stats={"ag*": "median"})
    assert _rows(short) == _rows(long)


def test_wrong_patterns_stop() -> None:
    stops(
        lambda: study().table(summary_stats={"AG*": "median"}).add_summary("age"),
        r"summary_stats=: no variable fits the pattern 'AG\*'", "a blank",
    )  # fmt: skip
    stops(
        lambda: study().table(summary_stats={"a*": "median", "xx": "n"}).add_summary(
            "age"), "summary_stats=", "no variable 'xx'",
    )  # fmt: skip
    stops(lambda: study().table(summary_stats={"a*": "n (%)"}), "count_stats=")
    stops(
        lambda: study().table(columns="arm", variables_in_columns=True,
                              summary_stats={"a*": "median"}).add_summary("age"),
        "variables_in_columns=True", "a pattern",
    )  # fmt: skip


def test_a_star_in_the_text_of_a_row_is_no_pattern() -> None:
    said = {"Mean *": "mean", "SD": "sd"}
    short = study().table(summary_stats=said).add_summary("age")
    assert _rows(short) == _rows(study().table().add_summary("age", stats=said))


def test_a_theme_sees_the_statistics_of_a_pattern() -> None:
    made = study(summary_stats={"ag*": ["mean", "n"]})
    assert str(made.theme("journal").table().add_summary("age"))


def test_a_dictionary_names_variables_also_without_a_star() -> None:
    """In a step the same keys stop: there they are the texts of rows."""
    table = events(summary_stats={"age": "median"}, count_stats={"term": "n"})
    rows = dict(_rows(table.add_count("term").add_summary("age", "weight")))
    median = events().add_summary("age", stats="median")
    assert rows["age, median"] == _rows(median)[0][1]
    assert rows["Rash"] == ["1", "2"]  # and not 1 (25) and 2 (40)
    assert "Mean (SD)" in " ".join(rows)  # the weight has the usual ones
    stops(lambda: events().add_summary("age", stats={"age": "median"}), "one step for")
