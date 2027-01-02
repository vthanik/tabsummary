"""``ts.concat()``: small tables below each other, as one table.

The numbers are counted by hand from the lists in ``table_data.py``:

    Age              60 65 70 81, mean 69.0 | 62 71 68 55 74, mean 66.0
    Any event        S01 S02 S03 S04 | S05 S06 S07 S08
    after the dose   S01 S02 S03 | S05 S06 S07 S08
    Serious          S01 | S06
"""

from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabreport as tr
from table_data import (
    EVENTS,
    SEVERITY,
    SUBJECTS,
    VISITS,
    labels,
    only_page,
    row,
    rows,
    safety,
    stops,
)
from test_table_label import printed

import tabsummary as ts

ANY = "Any event"
TEAE = {"teae": "Y"}
AGE = ["69.0", "66.0"]
SAFE: dict[str, Any] = {
    "id": "id", "by": "arm", "where": {"safe": "Y"},
    "levels": {"arm": ["Placebo", "Drug"]},
}  # fmt: skip


def people(**words: Any) -> Any:
    return safety().table(**words)


def events(**words: Any) -> Any:
    return safety().table(EVENTS, **words)


def both(**words: Any) -> Any:
    return ts.concat(
        {
            "Baseline": people().add_summary("age", stats="mean").add_count("sex"),
            "Safety": events(where=TEAE).add_count(rows=ANY),
        }
    )


# ---- what prints


def test_each_block_stands_below_its_text_with_its_own_data() -> None:
    assert only_page(both()).rows == [
        ("Baseline", ["", ""]), ("age, mean", AGE), ("sex, n (%)", ["", ""]),
        ("F", ["2 (50.0)", "3 (60.0)"]), ("M", ["2 (50.0)", "2 (40.0)"]),
        ("Safety", ["", ""]), ("Any event, n (%)", ["3 (75.0)", "4 (80.0)"]),
    ]  # fmt: skip


def test_indents_and_empty_lines() -> None:
    assert printed(both()) == [
        "Baseline", "  age, mean", "", "  sex, n (%)", "    F", "    M", "",
        "Safety", "  Any event, n (%)",
    ]  # fmt: skip


def test_a_list_has_no_texts_and_an_empty_text_prints_none() -> None:
    one, two = people().add_count("sex"), events().add_count(rows=ANY)
    listed = ts.concat([one, two])
    assert printed(listed) == ["sex", "  F", "  M", "", ANY]
    assert str(ts.concat({"": one, " ": two})) == str(listed)
    named = ts.concat({"": one, "Safety": two})
    assert printed(named) == ["sex", "  F", "  M", "", "Safety", "  Any event"]


def test_one_table_is_a_block_too() -> None:
    page = only_page(ts.concat({"Baseline": people().add_count("sex")}))
    assert labels(page) == ["Baseline", "sex", "F", "M"]


def test_blocks_of_one_start_do_not_change_it() -> None:
    table = people()
    made = ts.concat({
        "Age": table.add_summary("age", label=False, stats=["n", "mean"]),
        "Sex": table.add_count("sex", label=False),
    })  # fmt: skip
    assert labels(only_page(made)) == ["Age", "n", "Mean", "Sex", "F", "M"]
    stops(lambda: table, "no rows yet")


def test_a_label_in_a_block_is_indented() -> None:
    made = ts.concat({
        "Events": events(per_subject={"sev": SEVERITY}).add_count(
            "sev", label="Maximum severity", stats="n")
    })  # fmt: skip
    assert printed(made) == [
        "Events", "  Maximum severity", "    MILD", "    MODERATE", "    SEVERE",
    ]  # fmt: skip


def test_sections_rules_levels_and_labels_belong_to_their_block() -> None:
    """The worst grade: S04 of Placebo and S05 S07 of Drug have 2. Visits: all."""
    worst = events(per_subject={"grade": "highest"}, levels={"grade": {"Two": 2}})
    visits = safety().table(VISITS, row_groups="visit", where={"param": "Weight"})
    made = ts.concat({
        "Worst": worst.add_count("grade", stats="n"),
        "Weight": visits.add_count(rows="Measured", stats="n"),
        "All grades": events(per_subject={"grade": "each"}).add_count(
            "grade", stats="n"),
    })  # fmt: skip
    page = only_page(made)
    assert row(page, "Two") == ["1", "2"]
    assert rows(page, "Measured") == [["4", "5"], ["3", "4"]]
    # Any event of grade 2: S01 S04 | S05 S07
    assert row(page, "2") == ["2", "2"]


def test_pages_and_a_total() -> None:
    made = ts.concat([
        people(pages="sex", total=True).add_summary("age", stats="mean"),
        events(pages="sex", total=True).add_count(rows=ANY, stats="n"),
    ])  # fmt: skip
    women, men = made.pages
    assert row(women, "age") == ["62.5", "67.0", "65.2"]  # 125/2 201/3 326/5
    assert row(men, "Any event") == ["2", "1", "3"]


def test_blocks_that_are_put_together_already() -> None:
    made = ts.concat([both(), events().add_count(rows="Last", stats="n")])
    assert labels(only_page(made))[-3:] == ["Safety", ANY, "Last"]


def test_events_that_are_their_own_100_percent() -> None:
    """Placebo has the 7 events of S01 to S04, Drug the 7 of S05 to S08."""
    table = events().add_count("serious", count_rows=True, label=False)
    table = table.add_count(count_rows=True, rows={"Severe": {"sev": "SEVERE"}})
    who = people().add_count("sex")
    page = only_page(ts.concat({"Patients": who, "Events": table}))
    assert row(page, "Events") == ["(N=7)", "(N=7)"]
    assert row(page, "Y") == ["1 (14.3)", "1 (14.3)"]
    assert row(page, "Severe") == ["1 (14.3)", "1 (14.3)"]


def test_models_stand_with_models_only() -> None:
    table = people()
    words: Any = {"predictors": "age", "classes": [], "stats": "n"}
    made = ts.concat({
        "Weight": table.add_model("linear", value="weight", **words),
        "Age": table.add_model("linear", value="age", predictors="weight",
                               classes=[], stats="n"),
    })  # fmt: skip
    assert only_page(made).rows == [
        ("Weight", [""]), ("age", ["8"]), ("Age", [""]), ("weight", ["8"]),
    ]  # fmt: skip
    model = table.add_model("linear", value="weight", **words)
    stops(lambda: ts.concat([model, table.add_count("sex")]), "only with other models")


# ---- one step with data= is the same as a block


@pytest.mark.parametrize(
    "step",
    [
        lambda t, **w: t.add_count("term", label="Events", **w),
        lambda t, **w: t.add_count("term", inside="class", at_least=2, **w),
        lambda t, **w: t.add_count("term", denominator="with_record", **w),
        lambda t, **w: t.add_summary("grade", stats=["n", "mean"], per_subject={
            "grade": "highest"}, **w),
        lambda t, **w: t.add_rate(rows=ANY, count="subjects", time="age",
                                  time_unit="days", **w),
    ],
)  # fmt: skip
def test_a_step_with_data_prints_what_a_block_prints(step: Any) -> None:
    first = people().add_count("sex")
    one = step(first, data=EVENTS, where=TEAE)
    other = ts.concat([first, step(events(where=TEAE))])
    # A step names its own condition in the note. The block has it for all its rows.
    assert str(one).replace(" (teae: Y).", ".") == str(other)
    pd.testing.assert_frame_equal(one.numbers, other.numbers)


# ---- the steps after it


def test_title_footnote_look_and_files_come_after_it(tmp_path: Any) -> None:
    made = both().title("Table 1").add_footnote("Note.").row_labels(bold=True)
    assert str(made).splitlines()[0].strip() == "Table 1" and "Note." in str(made)
    made.save(tmp_path / "one.html")
    assert "Baseline" in (tmp_path / "one.html").read_text()


def test_comparison_missing_precision_and_explain_know_all_blocks() -> None:
    first = people().add_summary("age", stats="mean").add_count("sex")
    made = ts.concat({"Baseline": first, "Safety": events().add_count(rows=ANY)})
    page = only_page(made.add_comparison("p-value", reference="Placebo"))
    alone = only_page(first.add_comparison("p-value", reference="Placebo"))
    assert row(page, "age")[-1] == row(alone, "age")[-1] != ""
    assert row(page, "Any event")[-1] != ""
    exact = made.precision(mean=".2f", rows="Baseline > age")
    assert row(only_page(exact), "age") == ["69.00", "66.00"]
    assert "Counts 4 subjects" in str(made.explain("Safety > Any event", "Drug"))


@pytest.mark.parametrize(
    "step",
    [
        lambda t: t.add_count("sex"),
        lambda t: t.add_count(rows=ANY, data=EVENTS),
        lambda t: t.add_summary("age"),
        lambda t: t.add_rate(rows=ANY, count="events", time="age", time_unit="days"),
        lambda t: t.add_model("linear", value="age", predictors="weight", classes=[]),
        lambda t: t.add_survival(time="age", time_unit="days", event={"sex": "F"}),
        lambda t: t.add_all(),
        lambda t: t.add_numbers(pd.DataFrame({"a": ["x"], "b": [1]}), rows="a",
                                stats="{b}"),
    ],
)  # fmt: skip
def test_rows_cannot_follow_it(step: Any) -> None:
    stops(lambda: step(both()), r"add_\w+\(\): .*ts\.concat", "as a block")


# ---- the same subjects and the same columns


def test_subjects_are_compared_and_not_the_objects() -> None:
    """Two `ts.subject_data` of the same subjects, one of Polars and sorted."""
    other = ts.subject_data(pl.from_pandas(SUBJECTS[::-1]), **SAFE)
    made = ts.concat([people().add_count("sex"), other.table().add_count("region")])
    assert row(only_page(made), "Asia") == ["2 (50.0)", "2 (40.0)"]


def test_other_subjects_stop_also_with_the_same_n() -> None:
    first = people().add_count("sex")
    fewer = ts.subject_data(SUBJECTS, **SAFE | {"where": {"eff": "Y"}})
    stops(
        lambda: ts.concat({"One": first, "Two": fewer.table().add_count("sex")}),
        "'Two' has N=7", "'One' has N=9",
    )  # fmt: skip
    new = SUBJECTS.assign(id=SUBJECTS["id"].replace("S09", "S99"))
    strange = ts.subject_data(new, **SAFE)
    stops(
        lambda: ts.concat({"One": first, "Two": strange.table().add_count("sex")}),
        "'Two' has the same N as the block 'One', but other subjects: S09",
    )  # fmt: skip
    arms = {"S01": "Drug", "S05": "Placebo"}
    new = SUBJECTS.assign(arm=SUBJECTS["id"].map(arms).fillna(SUBJECTS["arm"]))
    moved = ts.subject_data(new, **SAFE)
    stops(
        lambda: ts.concat([first, moved.table().add_count("sex")]),
        "block 2 has subject S01 in another group than block 1", "wrong arm",
    )  # fmt: skip


def test_rows_without_an_id_need_the_same_data() -> None:
    data = SUBJECTS[SUBJECTS["safe"] == "Y"]
    table = ts.table(data, one_row_per_subject=True, columns="arm")
    made = ts.concat([table.add_count("sex"), table.add_summary("age", stats="mean")])
    assert row(only_page(made), "age") == AGE[::-1]  # Drug first
    other = ts.table(data[::-1], one_row_per_subject=True, columns="arm").add_count(
        "sex"
    )
    stops(lambda: ts.concat([table.add_count("sex"), other]), "id=")


@pytest.mark.parametrize(
    "words",
    [{"columns": "sex"}, {"pages": "sex"}, {"total": True}, {"subgroups": "sex"},
     {"columns": "arm", "stats_in_columns": True}],
    ids=str,
)  # fmt: skip
def test_other_columns_stop(words: Any) -> None:
    other = events(**words).add_count(rows=ANY)
    stops(
        lambda: ts.concat({"One": people().add_summary("age"), "Two": other}),
        f"'Two' has {next(iter(words))}=", "'One' has",
    )  # fmt: skip


def test_other_levels_of_a_column_stop() -> None:
    other = events(levels={"arm": ["Drug", "Placebo"]}).add_count(rows=ANY)
    stops(
        lambda: ts.concat({"One": people().add_count("sex"), "Two": other}),
        "'Two' has other levels= of arm",
    )  # fmt: skip


# ---- what it cannot be


@pytest.mark.parametrize(
    "step, name",
    [
        (lambda t: t.title("Table 1"), "title"),
        (lambda t: t.add_footnote("Note."), "add_footnote"),
        (lambda t: t.row_labels(bold=True), "row_labels"),
        (lambda t: t.precision(percent=".0f"), "precision"),
        (lambda t: t.precision(percent=".0f", rows="F"), "precision"),
        (lambda t: t.add_comparison("p-value"), "add_comparison"),
        (lambda t: t.add_missing(), "add_missing"),
    ],
)  # fmt: skip
def test_a_step_of_the_whole_table_in_a_block_stops(step: Any, name: str) -> None:
    table = people().add_count("sex")
    stops(
        lambda: ts.concat({"One": table, "Two": step(table)}),
        rf"'Two' has \.{name}\(\)", "after ts.concat",
    )  # fmt: skip


def test_what_it_cannot_take() -> None:
    table = people().add_count("sex")
    stops(lambda: ts.concat({}), "no table")
    stops(lambda: ts.concat([]), "no table")
    stops(lambda: ts.concat(table), "dictionary")  # type: ignore[arg-type]
    stops(lambda: ts.concat({"One": table, "Two": people()}), "'Two' has no rows")
    wrong: Any = {"One": table, "Two": safety()}
    stops(lambda: ts.concat(wrong), "'Two' is no table", r"\.table\(\)")
    stops(lambda: ts.concat([table, EVENTS]), "block 2 is no table")  # type: ignore[list-item]
    stops(lambda: ts.concat({1: table}), "not 1")  # type: ignore[dict-item]
    own = ts.table().add_numbers(
        pd.DataFrame({"a": ["x"], "b": [1]}), rows="a", stats="{b}"
    )
    stops(lambda: ts.concat([table, own]), "block 2 holds finished numbers")


def test_two_lines_above_an_n_stop() -> None:
    table = events().add_count("term", count_rows=True, label="Events")
    stops(lambda: ts.concat({"Safety": table}), "'Safety' has the line 'Events'")
    assert row(only_page(ts.concat([table])), "Events") == ["(N=7)", "(N=7)"]


def test_below_one_line_all_steps_have_the_same_100_percent() -> None:
    table = events().add_count("serious", count_rows=True).add_count(rows=ANY)
    stops(lambda: ts.concat({"Events": table}), "'Events'", "id=", "two blocks")


# ---- the theme of the study ----------------------------------------------------


def themed(*texts: str) -> ts.Table:
    ours = tr.Theme().precision(mean=".3f").add_footnote(*texts)
    return safety().theme(ours).table().add_summary("age", stats="mean")


def test_blocks_of_studies_with_different_themes_stop() -> None:
    """Else the first block would decide, and the other order gives another table."""
    plain = safety().table().add_count("sex")
    for blocks in ([plain, themed("A.")], [themed("A."), plain],
                   [themed("A."), themed("B.")]):  # fmt: skip
        stops(lambda b=blocks: ts.concat(b), "block 2", "different themes")
    named = {"Age": themed("A."), "Sex": plain}
    stops(lambda: ts.concat(named), "'Sex'", "'Age'", "theme")


def test_blocks_with_the_same_theme_go_on() -> None:
    text = str(ts.concat([themed("A."), themed("A.")]))
    assert text.count("69.000") == 2 and text.count("A.") == 1
