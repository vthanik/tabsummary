"""Faults of the tables that became tests: notes, labels, orders and stops."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import tabreport as tr
from table_data import SUBJECTS, full_rows, heading, labels, only_page, stops

import tabsummary as ts

SCORES = SUBJECTS[SUBJECTS["safe"] == "Y"].assign(
    score=[1, 2, 3, 4, 3, 5, 6, 8, 9], better=[0, 1, 0, 1, 0, 1, 1, 1, 0]
)
MODEL: dict[str, Any] = {
    "predictors": ["arm"], "classes": ["arm"], "reference": {"arm": "Placebo"},
}  # fmt: skip


def models(data: pd.DataFrame = SCORES, **said: Any) -> Any:
    return ts.table(data, id="id", levels={"arm": ["Placebo", "Drug"]}, **said)


# ---- models


@pytest.mark.parametrize(
    ("stats", "said"),
    [
        (["n", "estimate (ci)"], "Linear model, t confidence limits."),
        (["estimate (se)"], "Linear model."),
        (["estimate", "p-value"], "Linear model, type 3 F tests."),
        (["estimate (ci)", "p-value"],
         "Linear model, type 3 F tests, t confidence limits."),
    ],
)  # fmt: skip
def test_the_note_of_a_model_names_only_what_is_printed(
    stats: list[str], said: str
) -> None:
    table = models().add_model("linear", value="score", stats=stats, **MODEL)
    assert said in only_page(table).notes


@pytest.mark.parametrize("kind", ["logistic", "cox", "poisson"])
def test_no_note_about_tests_without_a_p_value(kind: str) -> None:
    said = {
        "logistic": {"event": {"better": 1}},
        "cox": {"time": "score", "event": {"better": 1}},
        "poisson": {"value": "better"},
    }[kind]
    without = models().add_model(kind, stats=["n", "estimate (ci)"], **said, **MODEL)
    notes = " ".join(only_page(without).notes)
    assert "Wald confidence limits." in notes and "test" not in notes
    notes = " ".join(only_page(models().add_model(kind, **said, **MODEL)).notes)
    assert "Wald confidence limits, Wald tests, type 3." in notes


def test_a_model_without_a_label_in_a_block_leaves_no_row() -> None:
    table = models().add_model("linear", value="score", label=False, **MODEL)
    table = ts.concat({"Score": table})
    assert labels(only_page(table)) == ["Score", "Placebo", "Drug"]
    assert "\nScore\n  Placebo  4" in str(table)


def test_the_p_value_has_the_same_heading_in_every_table() -> None:
    page = only_page(models().add_model("linear", value="score", **MODEL))
    assert heading(page.columns[-1])[-1] == "p-value"


# ---- counts


TERMS = pd.DataFrame(
    {
        "id": ["S1", "S2", "S3", "S4", "S1", "S2", "S3"],
        "class": ["Skin"] + ["Heart"] * 3 + ["Skin"] * 2 + ["Heart"],
        "term": ["Acne", "Angina", "Angina", "Angina", "Rash", "Rash", "Flutter"],
    }
)
"""Heart 3 subjects (Angina 3, Flutter 1), Skin 2 subjects (Rash 2, Acne 1)."""


@pytest.mark.parametrize("step", ["add_count", "add_rate"])
def test_sort_keeps_the_classes_that_levels_puts_in_order(step: str) -> None:
    rate = {"count": "subjects", "time": "days", "time_unit": "days"}
    names = {*TERMS["class"], *TERMS["term"]}

    def order(**levels: Any) -> list[str]:
        people = pd.DataFrame({"id": ["S1", "S2", "S3", "S4"], "days": 100})
        table = ts.subject_data(people, id="id", levels=levels).table(TERMS)
        said = {"inside": "class", "sort": "frequency"}
        said |= rate if step == "add_rate" else {}
        found = labels(only_page(getattr(table, step)("term", **said)))
        return [x for x in found if x in names]

    assert order() == ["Heart", "Angina", "Flutter", "Skin", "Rash", "Acne"]
    by_hand = ["Skin", "Rash", "Acne", "Heart", "Angina", "Flutter"]
    assert order(**{"class": ["Skin", "Heart"]}) == by_hand


def test_sort_orders_the_rows_that_it_was_asked_for() -> None:
    table = ts.table(TERMS, id="id", levels={"class": ["Skin", "Heart"]})
    page = only_page(table.add_count("class", sort="frequency"))
    assert labels(page)[-2:] == ["Heart", "Skin"]


@pytest.mark.parametrize(
    ("label", "printed"),
    [
        ("Number of deviations", "Number of deviations"),
        ("Total number of injections", "Total number of injections"),
        ("Any deviation", "Any deviation, events"),
    ],
)
def test_a_number_of_events_is_not_named_twice(label: str, printed: str) -> None:
    table = ts.table(TERMS, id="id").add_count(rows="Any term")
    page = only_page(table.add_count(rows=label, stats="events"))
    assert [x.strip() for x, _ in page.rows] == ["Any term, n (%)", printed]


# ---- notes and headings without a label


SMALL = pd.DataFrame(
    {
        "id": range(6), "arm": [*"AAABBB"], "sex": ["F", "M", None, "F", "M", "M"],
        "x": [0, 1, 2, 3, 0, 4.0], "t": [10, 20, 30, None, 40, 50.0],
        "e": [1, 0, 1, 0, 1, 1],
    }
)  # fmt: skip


def without_labels(**said: Any) -> Any:
    names = dict.fromkeys(["x", "t", "sex"], "")
    people = ts.subject_data(SMALL, id="id", by="arm", labels=names, **said)
    return people.table(SMALL)


def test_a_note_without_a_label_is_a_sentence() -> None:
    page = only_page(without_labels().add_summary("x", stats="geometric mean"))
    assert "2 values are 0; the logarithm is not defined." in page.notes
    said = {"count": "subjects", "time": "t", "time_unit": "days"}
    page = only_page(without_labels().add_rate(rows="E", where={"e": 1}, **said))
    assert "Excluded from the rates: 1 subject with missing t." in page.notes
    levels = {"sex": {"Women": "F", "Other": "!=F"}}
    page = only_page(without_labels(levels=levels).add_count("sex"))
    said = "Other: 1 subject with a missing value of sex is counted."
    assert said in page.notes


def test_a_covariate_without_a_label_has_its_name() -> None:
    table = without_labels().add_summary("x", "e", stats="mean")
    table = table.add_comparison("difference", reference="A", covariates=["x"])
    notes = only_page(table).notes
    assert "x: not compared, because it is a covariate." in notes
    assert "x is used as a number. For classes name it in levels=." in notes


def test_a_survival_time_without_a_label_has_its_unit() -> None:
    table = without_labels().add_survival(
        time="t", time_unit="days", event={"e": 1}, stats=["median", "events"]
    )
    page = only_page(table.add_count(rows="Any"))
    assert labels(page)[:2] == ["Days", "Median"]
    lost = "Excluded: 1 subject with missing time or event status."
    assert lost in page.notes


# ---- hours


@pytest.mark.parametrize(
    ("per", "rate"), [("24 hours", 0.8), ("1 day", 0.8), ("100 hours", 10 / 3)]
)
def test_a_rate_in_hours(per: str, rate: float) -> None:
    """Two subjects with an event in 60 hours: 0.8 for each day."""
    people = pd.DataFrame({"id": [1, 2, 3], "hours": [12, 24, 24]})
    table = ts.subject_data(people, id="id").table(people[:2])
    table = table.add_rate(
        rows="Any", count="subjects", time="hours", time_unit="hours", per=per,
        stats="rate",
    )  # fmt: skip
    found = table.numbers
    value = found[found["statistic"] == "rate"]["value"]
    assert list(value) == pytest.approx([rate])
    assert "1 year = 365.25 days." not in only_page(table).notes


# ---- a table of records


DOSES = pd.DataFrame(
    {
        "week": ["Week 1"] * 4 + ["Week 2"] * 4,
        "reaction": ["Fever", "Rash", None, "Withdrawal by subject"] * 2,
        "mg": [1, 2, None, 4, 2, 3, 4, 5], "days": [1, 2, 3, None, 5, 6, 7, 8],
        "ended": [1, 0] * 4,
    }
)  # fmt: skip


ROWS = "Counts are records, not persons."


def doses(**said: Any) -> Any:
    return ts.table(DOSES, count_rows=True, columns="week", **said)


def test_notes_about_records_do_not_speak_of_subjects() -> None:
    table = doses().add_count("reaction", denominator="with_value")
    assert only_page(table).notes == [
        ROWS, "Percentages: 100 % is the records with a value.",
    ]  # fmt: skip
    said = table.explain("Fever", "Week 1").text
    assert "Counts 1 record:" in said and "subject" not in said
    table = doses().add_count("reaction", denominator="with_record")
    said = "100 % is the records of this column."
    assert only_page(table).notes == [ROWS, f"Percentages: {said}"]
    explained = table.explain("Fever", "Week 1").text
    assert "the records of this column." in explained and "row group" not in explained
    table = ts.table(
        DOSES, count_rows=True, row_groups="week", denominator="with_record"
    )
    table = table.add_count("reaction")
    said = "100 % is the records of this column and row group."
    assert only_page(table).notes == [ROWS, f"Percentages: {said}"]
    explained = table.explain("Week 1 > Fever").text
    assert "the records of this column and row group." in explained
    table = doses().add_survival(time="days", time_unit="days", event={"ended": 1})
    lost = "Excluded: 1 record with missing time or event status."
    assert lost in only_page(table).notes
    table = ts.table(DOSES, count_rows=True).add_model(
        "linear", value="mg", predictors=["week"], classes=["week"],
        reference={"week": "Week 1"},
    )  # fmt: skip
    lost = "Model: 7 of 8 records. Missing values: mg (1)."
    assert only_page(table).notes[0] == lost and ROWS in only_page(table).notes


def test_the_words_of_the_user_stay_in_a_note_about_records() -> None:
    table = doses(levels={"reaction": ["Fever", "Rash"]}).add_count("reaction")
    assert only_page(table).notes == [
        ROWS,
        "Not shown: 2 records with another value of reaction (Withdrawal by subject).",
    ]


def test_a_step_of_events_has_notes_about_records() -> None:
    people = pd.DataFrame({"id": [1, 2], "arm": ["A", "B"]})
    events = DOSES.assign(id=[1, 2] * 4)
    table = ts.subject_data(people, id="id", by="arm").table()
    table = table.add_count(rows="Any")
    own: Any = {"data": events, "count_rows": True, "label": "Doses"}
    page = only_page(table.add_count("reaction", denominator="with_value", **own))
    assert "100 % is the records with a value." in " ".join(page.notes)


# ---- a condition in a note


def test_a_condition_in_a_note_has_the_label_of_its_level() -> None:
    levels = {"sex": {"Women": "F", "Men": "M"}, "arm": ["A", "B"]}
    data = SMALL.assign(term=["Gout", "Gout", "Gout", "Cough", "Gout", None])
    people = ts.subject_data(
        data, id="id", by="arm", levels=levels, labels={"sex": "Sex"}
    )
    table = people.table(data).add_count("term", at_risk={"Gout": {"sex": "M"}})
    said = "Gout: 100 % is the subjects at risk (Sex: Men)."
    assert said in only_page(table).notes
    assert "at risk of Gout (Sex: Men)." in table.explain("Gout", "A").text
    table = people.table(data).add_count(
        "term", where={"sex": ["M", "F"]}, denominator="with_value"
    )
    said = "Percentages: 100 % is the subjects with a value (Sex: Men or Women)."
    assert said in only_page(table).notes


def test_a_condition_without_a_level_of_its_own_stays() -> None:
    levels = {"sex": {"All": ["F", "M"]}, "x": {"Low": "<2", "High": ">=2"}}
    people = ts.subject_data(SMALL, id="id", by="arm", levels=levels)
    for where, said in [
        ({"sex": "F"}, "sex: F"), ({"x": ">=2"}, "x: High"), ({"x": ">=3"}, "x: >=3")
    ]:  # fmt: skip
        table = people.table(SMALL).add_count(rows="Any", where=where)
        assert f"; {said}." in table.explain("Any", "B").text


# ---- decimals


def decimals(table: Any, *names: str) -> list[int]:
    """The decimals of the first number in the first column of these rows."""
    found = dict(zip(labels(only_page(table)), only_page(table).rows, strict=True))
    first = [found[name][1][0].split()[0].partition(".")[2] for name in names]
    return [len(text) for text in first]


def test_the_more_exact_format_wins_in_any_order() -> None:
    table = ts.table(SMALL, id="id", columns="arm").add_summary("x", "t", stats="mean")
    for one, other in [
        ({"mean": ".3f"}, {"format": ".1f"}),
        ({"format": ".3f", "rows": "x"}, {"mean": ".1f"}),
        ({"mean": ".3f", "rows": "x"}, {"format": ".1f", "rows": "x"}),
    ]:
        for first, then in [(one, other), (other, one)]:
            both = table.precision(**first).precision(**then)
            assert decimals(both, "x") == [3], (first, then)
    last = table.precision(mean=".3f").precision(mean=".1f")
    assert decimals(last, "x", "t") == [1, 1]


def test_a_ratio_by_its_own_name_wins_over_all_ratios() -> None:
    table = ts.table(SMALL, id="id").add_model(
        "poisson", value="e", predictors=["arm"], classes=["arm"],
        reference={"arm": "A"}, stats="estimate",
    )  # fmt: skip
    for steps in [("rate_ratio", "ratio"), ("ratio", "rate_ratio")]:
        both = table
        for name in steps:
            both = both.precision(**{name: ".4f" if name == "rate_ratio" else ".1f"})
        assert only_page(both).rows[-1][1] == ["1.0000"]


def test_the_rule_is_the_same_for_finished_numbers() -> None:
    frame = pd.DataFrame({"term": ["a", "b"], "mean": [1.25, 2.5]})
    table = ts.table().add_numbers(frame, rows="term", stats="mean")
    for first, then in [(".1f", ".3f"), (".3f", ".1f")]:
        words = {".3f": {"mean": ".3f"}, ".1f": {"format": ".1f"}}
        both = table.precision(**words[first]).precision(**words[then])
        assert full_rows(only_page(both)) == [["1.250"], ["2.500"]]


@pytest.mark.parametrize("fixed", ["{mean:.1f}", "{mean:.1f} ({sd:.2f})"])
def test_decimals_in_stats_win_and_an_idle_step_stops(fixed: str) -> None:
    table = ts.table(SMALL, id="id", columns="arm").add_summary("x", stats=fixed)
    for said in [{"mean": ".3f"}, {"format": ".3f"}, {"mean": ".3f", "rows": "x"}]:
        with pytest.raises(ts.InputError, match="stand in stats= already"):
            _ = table.precision(**said).pages
    both = table.add_summary("t", stats="mean").precision(mean=".3f")
    assert decimals(both, labels(only_page(both))[0], "t") == [1, 3]


# ---- a text range on a numeric column


@pytest.mark.parametrize("text", ["30-50", "30 to 50", " 30 - 50 ", "30 through 50"])
def test_a_text_range_on_a_number_column_stops(text: str) -> None:
    for levels in ({"t": {"30 to 50": text}}, {"t": ["<30", text]}):
        table = ts.table(SMALL, id="id", columns="arm", levels=levels)
        stops(lambda table=table: table.add_count("t"), "t holds numbers", ">=30, <=50")
    table = ts.table(SMALL, id="id", columns="arm")
    stops(lambda: table.add_count(rows="A", where={"t": text}), ">=30, <=50")


def test_a_text_with_a_plus_on_a_number_column_stops() -> None:
    table = ts.table(SMALL, id="id", levels={"t": ["<30", "30+"]})
    stops(lambda: table.add_count("t"), "Write '>=30'")


def test_a_number_that_nobody_has_is_still_a_row_with_0() -> None:
    levels = {"t": {"None": 99, "Also none": ">90", "As text": "10"}}
    page = only_page(ts.table(SMALL, id="id", levels=levels).add_count("t"))
    found = {label.strip(): cells for label, cells in page.rows}
    assert found["None"] == found["Also none"] == ["0"]
    assert found["As text"] == ["1 (16.7)"]


# ---- intervals of a time to an event


def survival(stats: Any, **said: Any) -> Any:
    words = {"time": "t", "time_unit": "days", "event": {"e": 1}}
    return ts.table(SMALL, id="id").add_survival(stats=stats, **words, **said)


def test_the_note_of_the_follow_up_names_its_own_level() -> None:
    both = "Follow-up: reverse Kaplan-Meier method (events and censoring exchanged)"
    page = only_page(survival(["median (90% ci)", "follow-up (ci)"]))
    assert page.notes[:2] == [
        "Kaplan-Meier estimates with 90% CI (log-log method).",
        f"{both}, 95% CI (log-log method).",
    ]
    page = only_page(survival(["median (ci)", "follow-up (ci)"]))
    assert f"{both}." in page.notes


@pytest.mark.parametrize("method", ["log", "log-log", "wald"])
def test_a_method_for_a_fixed_interval_shows_what_to_write(method: str) -> None:
    stops(
        lambda: survival(f"event-free (90% {method} ci)", times=[20]),
        "one fixed method", re.escape(f"leave '{method}' out: \"event-free (90% ci)\""),
    )  # fmt: skip


def test_a_method_that_does_not_exist_shows_the_list() -> None:
    table = ts.table(SMALL, id="id")
    stops(lambda: table.add_count("sex", stats="% (90% log-log ci)"), "wilson", "byar")


# ---- one class of errors


def test_one_except_catches_the_steps_the_look_and_the_files(tmp_path: Path) -> None:
    table = ts.table(SMALL, id="id", columns="arm").add_summary("x")
    for wrong in [
        lambda: table.add_summary("nobody"),
        lambda: table.page(orientation="x"),
        lambda: table.borders("nowhere"),
        lambda: table.save(tmp_path / "no folder/table.pdf"),
        lambda: table.save(tmp_path / "table.xyz"),
    ]:
        with pytest.raises(ts.InputError):
            wrong()
    assert issubclass(tr.ReportError, ts.SummaryError)


def test_great_tables_says_that_the_paper_is_lost() -> None:
    pytest.importorskip("great_tables")
    table = ts.table(SMALL, id="id", columns="arm").add_summary("x")
    with pytest.warns(UserWarning, match="has no place for: paper"):
        table.page(orientation="portrait").to_gt()


def test_limits_line_up_only_with_those_of_the_same_variable() -> None:
    data = pd.DataFrame({"x": [1, 2], "y": [1000, 2000]})
    table = ts.table(data, one_row_per_subject=True).add_summary(
        "x", "y", stats="min, max"
    )
    lines = str(table).splitlines()
    (x,) = (line for line in lines if line.startswith("x "))
    (y,) = (line for line in lines if line.startswith("y "))
    assert x.split(maxsplit=1)[1].strip() == "1, 2"
    assert y.split(maxsplit=1)[1].strip() == "1000, 2000"
