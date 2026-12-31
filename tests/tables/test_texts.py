"""Own words for every text: ``.texts()``; empty lines: ``.blank_lines()``; and the
names in columns of their own: ``.headings()``."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import pandas as pd
import pytest
import tabreport as tr
from reference import LUNG

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 9),
        "arm": ["Placebo", "Drug"] * 4,
        "age": [61, 70, 58, 66, 72, 49, 55, 63],
        "sex": list("FMFFMMFM"),
        "better": [0, 1, 1, 1, 0, 0, 1, 1],
    }
)
VISITS = pd.DataFrame(
    [
        {"id": i, "test": test, "visit": visit, "value": 10.0 * k + i + visit}
        for k, test in enumerate(["ALT", "AST"])
        for visit in (1, 2)
        for i in range(1, 9)
    ]
)


def base() -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm", labels={"age": "Age"})


def visits() -> Any:
    out = base().over_time(VISITS, {"value": "Result"}, time="visit", within="test")
    return out.stats(["n", "mean (sd)"])


def model() -> Any:
    return ts.model(
        PEOPLE, kind="logistic", event={"better": 1}, predictors=["age", "arm"],
        reference={"arm": "Placebo"},
    )  # fmt: skip


def labels(table: Any) -> list[str]:
    return [x.strip() for x in str(table).splitlines()]


# ---- .texts()


def test_a_word_in_a_cell_can_be_another() -> None:
    table = model().texts({"reference": "Ref."})
    assert table.cell("Placebo", "Odds ratio") == "Ref."
    assert "reference" not in str(table)


def test_a_whole_text_changes_only_as_a_whole() -> None:
    table = base().summary(["age", "sex"]).texts({"n": "Subjects"})
    assert "Subjects" in [*table.frame["label"]]
    assert "sex, n (%)" in [*table.frame["label"]]


def test_other_words_change_inside_the_longer_texts() -> None:
    table = model().texts({"Odds ratio": "OR", "Wald": "WALD"})
    assert "OR (95% CI)" in str(table)
    assert "Odds ratio" not in str(table)
    assert "WALD confidence limits, WALD tests" in table.notes[-1]


def test_a_part_of_a_word_never_changes() -> None:
    with pytest.raises(ts.InputError, match="there is no text 'Plac'"):
        base().summary("sex").texts({"Plac": "x"})


def test_the_number_of_subjects_in_a_heading() -> None:
    table = base().summary("sex").texts({"N = {n}": "(N={n})"})
    assert str(table).count("(N=4)") == 2
    assert "N = 4" not in str(table)
    assert "(N=4)" in table.gt().as_raw_html()
    assert "(N=4)" in table._repr_html_()
    beside = base().summary("sex", across="levels")
    assert str(beside.texts({"N = {n}": "(N={n})"})).count("(N=4)") == 2
    assert "N = 4" not in str(base().summary("sex").texts({"N = {n}": ""}))


def test_an_empty_text_takes_a_note_away() -> None:
    table = base().summary("age").stats("mean (ci)")
    note = "95% CI for means: t interval."
    assert note in table.notes
    for empty in ("", None):
        assert table.texts({note: empty}).notes == table.notes[1:]


def test_a_text_that_is_not_there_stops_with_help() -> None:
    with pytest.raises(ts.InputError, match="Did you mean 'reference'"):
        model().texts({"refrence": "Ref."})


@pytest.mark.parametrize("bad", ["Ref.", {"n": 3}, {3: "n"}, {" ": "n"}])
def test_what_is_no_dictionary_of_texts(bad: Any) -> None:
    with pytest.raises(ts.InputError, match=r"\.texts\(\)"):
        base().summary("age").texts(bad)


def test_the_sign_for_no_value_has_its_own_word() -> None:
    with pytest.raises(ts.InputError, match=r"\.stats\(no_value='-'\)"):
        base().summary("age").texts({"NE": "-"})


def test_texts_of_the_subjects_reach_every_table_and_never_stop() -> None:
    all_ = base().texts({"Mean (SD)": "Average (SD)", "reference": "Ref."})
    assert "Average (SD)" in [*all_.summary("age").frame["label"]]
    assert "Average" not in str(all_.summary("sex"))
    assert "Average (SD)" in str(all_.over_time(VISITS, "value", time="visit",
                                                where={"test": "ALT"}))  # fmt: skip


def test_the_numbers_stay_as_they_are() -> None:
    table = base().summary(["age", "sex"])
    changed = table.texts({"Mean (SD)": "Average", "sex, n (%)": "Sex"})
    pd.testing.assert_frame_equal(changed.numbers, table.numbers)


def test_a_step_after_it_keeps_the_texts() -> None:
    table = base().summary("age").texts({"Mean (SD)": "Average"}).precision(mean=".3f")
    assert table.cell("Average", "Drug").startswith("62.000")


def test_texts_of_a_combined_table() -> None:
    both = ts.combine({"One": base().summary("age"), "Two": base().summary("sex")})
    table = both.texts({"One": "First", "Mean (SD)": "Average"}).precision(mean=".3f")
    assert "First" in [*table.frame["label"]]
    assert table.cell("Average", "Drug").startswith("62.000")
    with pytest.raises(ts.InputError, match="no text 'Three'"):
        both.texts({"Three": "x"})


# ---- .blank_lines()


def empty_before(table: Any) -> list[str]:
    """The names that stand below an empty line."""
    lines = str(table).splitlines()
    return [b.split()[0] for a, b in pairwise(lines) if not a]


def test_an_empty_line_between_the_groups() -> None:
    assert empty_before(visits()) == []
    assert empty_before(visits().blank_lines()) == ["AST"]
    assert empty_before(visits().blank_lines("visit")) == ["2", "AST", "2"]
    assert empty_before(visits().blank_lines().blank_lines(False)) == []


def test_rows_without_a_group_stay_together() -> None:
    counts = base().summary(["age", "sex"], flags={"Better": {"better": 1}})
    assert empty_before(counts.stats("mean (sd)").blank_lines()) == ["sex,", "Better,"]
    # An interval in a row of its own makes no group of its mean.
    table = base().summary("age").stats(["mean", "mean ci", "median"]).blank_lines()
    assert empty_before(table) == []


def test_empty_lines_are_not_rows_of_the_data() -> None:
    table = visits()
    pd.testing.assert_frame_equal(table.blank_lines().frame, table.frame)


def rows_of(html: str) -> list[str]:
    import re

    body = html.partition("<tbody")[2]
    texts = [re.sub(r"<[^>]*>", " ", one) for one in body.split("</tr>")]
    return [" ".join(one.replace("\u00a0", " ").split()) for one in texts][:-1]


@pytest.mark.parametrize("headings", ["row", "column", "repeat"])
def test_empty_lines_in_the_other_outputs(headings: str) -> None:
    table = visits().headings(headings)
    before = rows_of(table.gt().as_raw_html())
    after = rows_of(table.blank_lines().gt().as_raw_html())
    assert after.count("") == before.count("") + 1
    assert [x for x in after if x] == [x for x in before if x]
    before = rows_of(table._repr_html_())
    after = rows_of(table.blank_lines()._repr_html_())
    assert after.count("") == before.count("") + 1
    assert [x for x in after if x] == [x for x in before if x]


def test_two_levels_do_not_print_a_name_twice() -> None:
    page = visits().headings().blank_lines("visit")._repr_html_()
    assert page.count("ALT") == page.count("AST") == 1


@pytest.mark.parametrize("bad", [-1, 0, 1.5, ["test"], None])
def test_blank_lines_takes_a_column(bad: Any) -> None:
    with pytest.raises(ts.InputError, match=r"is not a column\. For no empty rows"):
        visits().blank_lines(bad)
    with pytest.raises(ts.InputError, match=r"For every 2 rows write every=2"):
        visits().blank_lines(2)


def test_an_empty_line_after_a_number_of_rows() -> None:
    long = pd.DataFrame({"id": [1, 2, 3, 4, 5], "term": list("abcde")})
    flat = base().counts(long, "term", sort="alphabet")
    assert empty_before(flat.blank_lines(every=2)) == ["c", "e"]
    assert empty_before(flat.blank_lines(every=2).blank_lines(False)) == []
    assert empty_before(ts.combine([flat]).blank_lines(every=3)) == ["d"]
    # Two statistics for each visit, so it is the same as after each visit
    for headings in ("row", "column", "repeat"):
        table = visits().headings(headings)
        assert str(table.blank_lines(every=2)) == str(table.blank_lines("visit"))
        html = rows_of(table.blank_lines(every=2)._repr_html_())
        assert html == rows_of(table.blank_lines("visit")._repr_html_())
    # A third statistic: counted anew in each block, and no block without its line
    three = visits().stats(["n", "mean (sd)", "median"])
    assert empty_before(three.blank_lines(every=2)) == [
        "Median", "2", "Median", "AST", "Median", "2", "Median",
    ]  # fmt: skip
    # A row stays with the interval below it, and a class with its first term
    age = base().summary("age").stats(["mean", "mean ci", "median", "sd"])
    assert empty_before(age.blank_lines(every=1)) == ["Median", "SD"]
    two = base().summary("age").stats(["mean", "mean ci", "median ci", "sd", "n"])
    assert "SD" in empty_before(two.blank_lines(every=1))
    tree = long.assign(soc=list("AAABB"))
    events = base().counts(tree, ["soc", "term"], sort="alphabet")
    assert empty_before(events.blank_lines(every=2)) == ["c", "B"]
    # Rows without a heading behind a block do not belong to it
    mixed = base().summary(["sex", "age"]).stats("mean")
    assert empty_before(mixed.blank_lines(every=5)) == ["Age,"]


@pytest.mark.parametrize(
    ("said", "text"),
    [
        ({"every": 0}, "every=0 is not a number of rows"),
        ({"every": True}, "every=True is not a number of rows"),
        ({"every": "visit"}, r"write \.blank_lines\('visit'\)"),
        ({"after": "visit", "every": 2}, "not both"),
        ({"after": False, "every": 2}, "not both"),
    ],
)
def test_a_wrong_number_of_rows_is_an_error(said: Any, text: str) -> None:
    with pytest.raises(ts.InputError, match=text):
        visits().blank_lines(**said)


def test_a_column_says_after_which_block_the_empty_line_stands() -> None:
    for headings in ("row", "column", "repeat"):
        table = visits().headings(headings)
        assert str(table.blank_lines("test")) == str(table.blank_lines())
        assert str(table.blank_lines("visit")) != str(table.blank_lines("test"))
    with pytest.raises(ts.InputError, match=r"'tets' makes no block.*mean 'test'"):
        visits().blank_lines("tets")
    with pytest.raises(ts.InputError, match=r"'sex' makes no block.*'test', 'visit'"):
        visits().blank_lines("sex")


def test_the_column_of_a_class_makes_a_block() -> None:
    events = pd.DataFrame({
        "id": [1, 2, 3, 1], "soc": ["A", "A", "B", "B"], "term": ["x", "y", "z", "v"],
    })
    table = base().counts(events, ["soc", "term"])
    assert empty_before(table.blank_lines("soc")) == ["B"]
    under = base().counts(events, ["soc", "term"], flags={"Any": {"id": [1, 2, 3]}})
    assert empty_before(under.blank_lines("soc")) == ["B"]


def test_a_column_works_for_a_study_and_for_combined_tables() -> None:
    study = base().blank_lines("visit")
    table = study.over_time(VISITS, {"value": "Result"}, time="visit", within="test")
    assert str(table.stats(["n", "mean (sd)"])) == str(visits().blank_lines("visit"))
    assert str(study.summary("age")) == str(base().summary("age"))  # has no visits
    ages = base().summary(["age", "sex"])
    both = ts.combine({"Who": ages, "Labs": visits()}).blank_lines("visit")
    assert empty_before(both) == ["Labs", "2", "AST", "2"]
    both = ts.combine({"Labs": visits(), "Who": ages}).blank_lines("visit")
    assert empty_before(both) == ["2", "AST", "2", "Who"]  # though Who has no visits
    assert empty_before(ts.combine([ages, visits()]).blank_lines("test")) == [
        "ALT", "AST",
    ]  # fmt: skip
    with pytest.raises(ts.InputError, match="'site' makes no block"):
        ts.combine([ages, visits()]).blank_lines("site")


def test_a_column_works_for_listings_and_ready_numbers() -> None:
    numbers = pd.DataFrame({
        "part": ["P", "P", "Q", "Q"], "row": ["a", "b", "a", "b"], "x": [1, 2, 3, 4],
    })
    table = ts.from_numbers(numbers, rows=["part", "row"]).stats("{x}")
    assert empty_before(table.blank_lines("part")) == ["Q"]
    table = ts.from_numbers(numbers, rows="row", within="part").stats("{x}")
    assert empty_before(table.blank_lines("part")) == ["Q"]
    days = numbers.assign(day=1)
    table = ts.listing(days, "x", rows="row", columns="day", within="part")
    assert empty_before(table.blank_lines("part")) == ["Q"]


# ---- .headings()


def test_a_column_for_every_name() -> None:
    frame = visits().headings().frame
    assert [*frame["label_1"]] == ["ALT", "", "", "", "AST", "", "", ""]
    assert [*frame["label_2"]] == ["1", "", "2", "", "1", "", "2", ""]
    assert [*frame["label_3"]] == ["n", "Mean (SD)"] * 4
    assert "indent_level" not in frame


def test_the_names_in_every_row() -> None:
    frame = visits().headings("repeat").frame
    assert [*frame["label_1"]] == ["ALT"] * 4 + ["AST"] * 4
    assert [*frame["label_2"]] == ["1", "1", "2", "2"] * 2


def test_the_numbers_are_the_same_in_every_display() -> None:
    want = [r for r in visits().frame["Drug"] if r]
    for display in ("column", "repeat"):
        assert [*visits().headings(display).frame["Drug"]] == want


def test_the_titles_of_the_columns() -> None:
    assert "test  visit  Result" in " ".join(labels(visits().headings()))
    table = visits().headings(names=["Parameter", "Visit", "Statistic"])
    head = next(x for x in labels(table) if x.startswith("Parameter"))
    assert head.split()[:3] == ["Parameter", "Visit", "Statistic"]
    for page in (table.gt().as_raw_html(), table._repr_html_()):
        assert "Parameter" in page
        assert "Statistic" in page


def test_a_count_of_a_class_stands_beside_its_name() -> None:
    events = pd.DataFrame(
        {"id": [1, 2, 4], "class": ["Skin", "Skin", "Eye"], "term": ["a", "b", "c"]}
    )
    table = base().counts(events, {"class": "Class", "term": "Term"}).headings()
    frame = table.frame
    assert [*frame["label_1"]] == ["Skin", "", "", "Eye", ""]
    assert [*frame["label_2"]] == ["", "a", "b", "", "c"]
    assert next(iter(frame["Drug"])) == "1 (25.0)"


def test_an_interval_stays_below_its_mean() -> None:
    frame = base().summary(["age"]).stats(["mean", "mean ci"]).headings().frame
    assert [*frame["label_2"]] == ["Mean", "  95% CI"]


def test_comparisons_models_and_combined_tables_take_it_too() -> None:
    table = base().summary("sex").compare("Placebo", place="below").headings()
    assert "label_1" in table.frame
    assert [*model().headings().frame["label_1"]] == ["age", "arm", ""]
    both = ts.combine({"One": base().summary("age"), "Two": base().summary("sex")})
    assert [x for x in both.headings().frame["label_1"] if x] == ["One", "Two"]


def test_a_file_of_every_display(tmp_path: Any) -> None:
    for display in ("row", "column", "repeat"):
        table = visits().headings(display).blank_lines()
        tr.Report(table).save(tmp_path / f"{display}.rtf")
        assert (tmp_path / f"{display}.rtf").stat().st_size > 1000


def test_none_leaves_a_column_of_names_out() -> None:
    whole = visits().headings("repeat").frame
    table = visits().headings("repeat", names=["Test", None, "Statistic"])
    assert [*table.frame["label_1"]] == [*whole["label_1"]]
    assert [*table.frame["label_2"]] == [*whole["label_3"]]
    assert "label_3" not in table.frame
    assert [*table.frame["Drug"]] == [*whole["Drug"]]
    page = tr.Report(table.headings(names=["Test", None, "Statistic"]))._repr_html_()
    assert "Statistic" in page
    assert ">visit<" not in page
    both = ts.combine({"One": visits(), "Two": visits()})
    assert "label_4" in both.headings().frame
    frame = both.headings(names=["Part", "Test", None, "Statistic"]).frame
    assert "label_4" not in frame


def test_wrong_words_of_headings() -> None:
    with pytest.raises(ts.InputError, match="display= must be one of"):
        visits().headings("side")
    with pytest.raises(ts.InputError, match="list of texts"):
        visits().headings(names="Parameter")
    with pytest.raises(ts.InputError, match="only one column of labels"):
        visits().headings("row", names=["Parameter", "Visit"])


def test_an_unknown_word_in_the_text_of_n() -> None:
    table = ts.summary(LUNG, "age", by="sex")
    with pytest.raises(ts.InputError, match=r"\{years\} is not known"):
        table.texts({"N = {n}": "N = {n}; {years}"})
    assert "n=137" in str(table.texts({"N = {n}": "n={n}"}))


# ---- one place: "Smoker > Yes"


TWICE = pd.DataFrame(
    {
        "id": range(8),
        "arm": ["Drug", "Placebo"] * 4,
        "resp": ["Yes", "No"] * 3 + ["Yes", "Yes"],
        "smoker": ["Yes", "No", "No", "Yes"] * 2,
        "age": [50, 61, 47, 70, 66, 58, 49, 73],
        "sex": ["F", "F", "M", "M"] * 2,
    }
)
WITH_LABELS = {"resp": "Response", "smoker": "Smoker", "age": "Age"}


def _twice(**more: object) -> ts.Result:
    return ts.subject_data(TWICE, id="id", by="arm").summary(WITH_LABELS, **more)


def _labels(table: ts.Result) -> list[str]:
    return [row.label for row in table._board.rows]


def test_a_text_alone_changes_everywhere_and_a_path_in_one_place() -> None:
    assert _labels(_twice().texts({"Yes": "Y"})).count("Y") == 2
    one = _labels(_twice().texts({"Smoker > Yes": "Current"}))
    assert one.count("Yes") == 1 and one[one.index("Smoker, n (%)") + 2] == "Current"
    # With the whole label above it too
    same = _twice().texts({"Smoker, n (%) > Yes": "Current"})
    assert _labels(same) == one


def test_the_path_wins_over_the_text_alone_in_any_order() -> None:
    first = {"Smoker > Yes": "Current", "Yes": "Y", "Smoker": "Smoking"}
    last = dict(reversed(first.items()))
    for texts in (first, last):
        found = _labels(_twice().texts(texts))
        assert found[found.index("Smoking, n (%)") + 2] == "Current"
        assert found.count("Y") == 1


def test_a_path_that_fits_several_places_changes_them_all() -> None:
    table = _twice(within="sex")
    every = _labels(table.texts({"Smoker > Yes": "Current"}))
    assert every.count("Current") == 2
    women = _labels(table.texts({"F > Smoker > Yes": "Current"}))
    assert women.count("Current") == 1 and women.index("Current") < women.index("M")
    named = _labels(table.texts({"F > Smoker": "Smokes"}))
    assert named.count("Smokes, n (%)") == named.count("Smoker, n (%)") == 1


def test_a_sign_in_a_real_label_is_no_path() -> None:
    levels = {"resp": {"A > B": "Yes", "Other": "No"}}
    assert "High" in _labels(_twice(levels=levels).texts({"A > B": "High"}))


def test_a_path_that_is_not_there_says_what_there_is() -> None:
    with pytest.raises(ts.InputError, match="'Smoker, n \\(%\\) > Yes'"):
        _twice().texts({"Smokers > Yes": "Current"})
    study = ts.subject_data(TWICE, id="id", by="arm").texts({"Smoker > Yes": "Now"})
    assert "Now" in _labels(study.summary("smoker", labels={"smoker": "Smoker"}))
    assert "Now" not in _labels(study.summary("age"))


def test_a_cell_is_found_by_its_new_name() -> None:
    table = _twice().texts({"Smoker": "Smoking", "Response > Yes": "Better"})
    assert table.cell("Smoking > Yes", "Drug") == _twice().cell("Smoker > Yes", "Drug")
    assert table.cell("Response > Better", "Drug") == "4 (100)"


def test_a_path_in_a_combined_table() -> None:
    both = ts.combine({"One": _twice(), "Two": _twice()})
    found = _labels(both.texts({"Two > Smoker > Yes": "Current"}))
    assert found.count("Current") == 1 and found.index("Current") > found.index("Two")


def test_the_name_of_a_group_changes_wherever_it_is_repeated() -> None:
    table = _twice().stats("mean (sd)").compare("Placebo")
    for new in ("Control", "Control (N = {n})"):
        page = str(table.texts({"Placebo": new}))
        assert "minus Control" in page and "Placebo" not in page
    ratio = _twice().compare("Placebo", "risk ratio")
    assert "Placebo" not in str(ratio.texts({"Placebo": "Control"}))
    below = _twice().compare("Placebo", "difference", place="below")
    assert "from Control" in str(below.texts({"Placebo": "Control"}))
    gone = TWICE.assign(age=TWICE["age"].where(TWICE["id"] > 1))
    mean = ts.summary(gone, "age", by="arm").stats("mean")
    assert "(Drug: 1, Placebo: 1)" in mean.notes[0]
    assert "(Drug: 1, Control: 1)" in mean.texts({"Placebo": "Control"}).notes[0]
