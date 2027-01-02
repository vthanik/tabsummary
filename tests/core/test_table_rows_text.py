"""``rows="Any event"`` is one row that counts everybody of the step.

The counts are made by hand from the lists in ``table_data.py``, or with pandas.

    Any event      S01 S02 S03 S04 | S05 S06 S07 S08
    The worst one  Mild      S02 S03 | S08
                   Moderate  S04     | S05 S07
                   Severe    S01     | S06
"""

import re
from typing import Any

import pandas as pd
import pytest
from table_data import (
    EVENTS,
    SEVERITY,
    SUBJECTS,
    cell,
    content,
    labels,
    only_page,
    pilot,
    pilot_safety,
    row,
    rows,
    safety,
    share_of,
    stops,
)

import tabsummary as ts

ANY = "Any event"
TEXTS = {"class": "Body system", "term": "Event", "sev": "Worst severity"}
DAYS = {"count": "events", "time": "age", "time_unit": "days"}


def events(**words: Any) -> Any:
    return safety().table(EVENTS, labels=TEXTS, **words)


def worst(**words: Any) -> Any:
    return events(per_subject={"sev": SEVERITY}, **words)


# ---- one row, and then the values or the blocks


def test_with_a_column_the_values_stand_below_the_row() -> None:
    page = only_page(worst().add_count("sev", rows=ANY))
    assert page.rows == [
        (ANY, ["4 (100)", "4 (80.0)"]),
        ("MILD", ["2 (50.0)", "1 (20.0)"]),
        ("MODERATE", ["1 (25.0)", "2 (40.0)"]),
        ("SEVERE", ["1 (25.0)", "1 (20.0)"]),
    ]


def test_the_values_are_indented_and_no_empty_line_is_between_them() -> None:
    table = worst().add_count("sev", rows=ANY)
    table = table.add_count("sev", inside="class", label=False)
    lines = str(table).splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith(ANY))
    assert [line[:7].rstrip() for line in lines[at + 1 : at + 6]] == [
        "  MILD", "  MODER", "  SEVER", "", "Allergy",
    ]  # fmt: skip


def test_inside_has_the_row_once_and_first() -> None:
    page = only_page(events().add_count("term", inside="class", rows=ANY))
    assert labels(page)[:3] == [ANY, "Allergy", "Itching"]
    assert rows(page, ANY) == [["4 (100)", "4 (80.0)"]]


PLACES: list[Any] = [
    {},
    {"total": True},
    {"pages": "sex"},
    {"row_groups": "sex"},
    {"subgroups": "sex"},
    {"columns": ["arm", "sev"], "per_subject": {"sev": SEVERITY}},
    {"columns": "arm", "stats_in_columns": True},
    {"denominator": "with_record"},
]
WORDS: list[Any] = [
    {},
    {"where": {"teae": "Y"}},
    {"denominator": "with_record"},
    {"denominator": "row_total"},
    {"at_risk": {"Rash": {"sex": "F"}}},
    {"denominator_by": "sex"},
    {"stats": ["n (%)", "events"]},
    {"stats": "n (%) [events]"},
]
CASES = [
    (places, words)
    for places in PLACES
    for words in WORDS
    # sex has to split the rows, and the worst event alone has no number of events
    if (words.get("denominator_by") != "sex" or "sex" in places.values())
    and not ("stats" in words and "per_subject" in places)
]


@pytest.mark.parametrize("places, words", CASES, ids=str)
def test_it_prints_what_two_steps_print(places: Any, words: Any) -> None:
    """The row can be a step of its own too. With "with_record" a where= in the step
    would be its 100 %, so there it stands in the table."""
    if "with_record" in places.values() and "where" in words:
        places, words = {**places, **words}, {}
    table = events(**places)
    own = {k: v for k, v in words.items() if k != "at_risk"}
    two = table.add_count(rows=ANY, **own).add_count("term", inside="class", **words)
    one = table.add_count("term", inside="class", rows=ANY, **words)
    assert content(one) == content(two)
    assert str(one) == str(two)
    pd.testing.assert_frame_equal(one.numbers, two.numbers)


def test_a_block_and_several_outer_columns_have_it_once() -> None:
    words: Any = {"rows": ANY, "stats": "n"}
    serious = events(where={"serious": "Y"})
    page = only_page(ts.concat({
        "All": events().add_count("term", inside=["sev", "class"], **words),
        "Serious": serious.add_count("term", inside="class", **words),
    }))  # fmt: skip
    # Serious: S01 with a rash, S06 with a headache
    assert rows(page, ANY) == [["4", "4"], ["1", "1"]]
    assert labels(page)[:2] == ["All", ANY]


def test_each_section_has_its_own_row() -> None:
    table = events(row_groups="sev")
    page = only_page(table.add_count("term", inside="class", rows=ANY, stats="n"))
    # Mild S01 S02 S03 | S05 S08, moderate S01 S04 | S05 S07, severe S01 | S06
    assert rows(page, ANY) == [["3", "2"], ["2", "2"], ["1", "1"]]


# ---- the row comes from the records


@pytest.mark.parametrize(
    "more",
    [{"at_least": 3}, {"top": 1}, {"sort_by": "Drug"}, {"at_least": "99%"}],
    ids=str,
)
def test_no_limit_and_no_order_touches_the_row(more: Any) -> None:
    words = {"inside": "class", "stats": ["n", "events"], **more}
    page = only_page(events().add_count("term", rows=ANY, **words))
    assert labels(page)[0] == ANY
    # 7 events of 4 subjects in each group, also those of the hidden terms
    assert [cells for _, cells in page.rows[1:3]] == [["4", "4"], ["7", "7"]]


def test_the_highest_value_is_chosen_again_over_all_events() -> None:
    """S01 has a severe rash and a moderate headache: severe over all."""
    table = worst().add_count("sev", rows=ANY, stats="n")
    page = only_page(table.add_count("sev", inside="term", stats="n", label=False))
    assert [cells for _, cells in page.rows[:4]] == [
        ["4", "4"], ["2", "1"], ["1", "2"], ["1", "1"],
    ]  # fmt: skip
    at = labels(page).index("Headache")
    assert [cells for _, cells in page.rows[at : at + 4]] == [
        ["2", "3"], ["1", "1"], ["1", "1"], ["0", "1"],
    ]  # fmt: skip


def test_a_mild_event_is_mild_below_its_term_and_severe_over_all() -> None:
    """In the public study, counted with pandas."""
    adae, adsl = pilot("adae"), pilot("adsl")
    adsl = adsl[adsl["SAFFL"] == "Y"]
    adae = adae[adae["TRTEMFL"] == "Y"].merge(adsl[["USUBJID", "TRT01A"]])
    rank = adae["AESEV"].map(SEVERITY.index)
    over_all = rank.groupby(adae["USUBJID"]).max()
    pruritus = adae["AEDECOD"] == "Pruritus"
    own = rank[pruritus].groupby(adae["USUBJID"]).max()
    other = own[(own == 0) & (over_all.loc[own.index] == 2)].index
    assert len(other) > 0  # mild Pruritus, and a severe event elsewhere
    table = pilot_safety().table(
        adae, per_subject={"AESEV": SEVERITY}, levels={"AESEV": SEVERITY}
    )
    table = table.add_count(
        "AESEV", inside="AEDECOD", rows=ANY, stats="n", at_least="12%"
    )
    page = only_page(table)
    at = labels(page).index("Pruritus")
    arms = adae.drop_duplicates("USUBJID").set_index("USUBJID")["TRT01A"]
    mild = (own == 0).groupby(arms.loc[own.index]).sum()
    assert page.rows[at + 1][0] == "MILD"
    for i, column in enumerate(page.columns):
        assert page.rows[at + 1][1][i] == str(mild[column[0].split("\n")[0]])


@pytest.mark.parametrize("words", [{"rows": ANY}, {"rows": ANY, "inside": "class"}])
def test_two_grades_of_a_subject_still_stop(words: Any) -> None:
    """S01 has grade 1 and 3 of an allergy, and nobody said which one counts."""
    stops(lambda: events().add_count("grade", **words), "S01", "per_subject=")
    table = events(per_subject={"grade": "highest"})
    assert row(only_page(table.add_count("grade", **words)), ANY) == [
        "4 (100)", "4 (80.0)",
    ]  # fmt: skip


def test_texts_without_an_order_say_that_a_subject_has_several() -> None:
    """As without the row: 3 + 2 + 1 are more than the 4 subjects of Placebo."""
    page = only_page(events().add_count("sev", rows=ANY, stats="n"))
    assert [cells[0] for _, cells in page.rows] == ["4", "3", "2", "1"]
    assert any("can be in more than one row" in note for note in page.notes)


def test_where_holds_for_the_row_too() -> None:
    """Without S04, whose event is not treatment-emergent."""
    made = worst().add_count("sev", rows=ANY, where={"teae": "Y"}, stats="n")
    assert only_page(made).rows == [
        (ANY, ["3", "4"]), ("MILD", ["2", "1"]), ("MODERATE", ["0", "2"]),
        ("SEVERE", ["1", "1"]),
    ]  # fmt: skip


def test_an_empty_value_is_counted_in_the_row() -> None:
    data = EVENTS.assign(sev=EVENTS["sev"].where(EVENTS["id"] != "S04"))
    table = safety().table(data, per_subject={"sev": SEVERITY})
    page = only_page(table.add_count("sev", rows=ANY, stats="n"))
    assert row(page, ANY) == ["4", "4"]
    assert row(page, "Missing") == ["1", "0"]


def test_the_public_study_counted_with_pandas() -> None:
    adae, adsl = pilot("adae"), pilot("adsl")
    adsl = adsl[adsl["SAFFL"] == "Y"]
    adae = adae[adae["TRTEMFL"] == "Y"].merge(adsl[["USUBJID", "TRT01A"]])
    wanted = adae.groupby("TRT01A")["USUBJID"].nunique()
    rank = adae.assign(rank=adae["AESEV"].map(SEVERITY.index))
    severe = rank.groupby(["TRT01A", "USUBJID"])["rank"].max() == 2
    severe = severe.groupby("TRT01A").sum()
    size = adsl.groupby("TRT01A").size()
    table = pilot_safety().table(
        adae, per_subject={"AESEV": SEVERITY}, levels={"AESEV": SEVERITY}
    )
    page = only_page(table.add_count("AESEV", rows=ANY, stats="n/N"))
    for arm in wanted.index:
        assert cell(page, ANY, arm) == f"{wanted[arm]}/{size[arm]}"
        assert cell(page, "SEVERE", arm) == f"{severe[arm]}/{size[arm]}"


def rated() -> Any:
    words = {"where": {"safe": "Y"}, "levels": {"arm": ["Placebo", "Drug"]}}
    people = ts.subject_data(SUBJECTS.assign(days=100), id="id", by="arm", **words)
    return people.table(EVENTS)


def test_rates_have_it_too() -> None:
    words = {"count": "events", "time": "days", "time_unit": "days", "per": "100 days"}
    words["stats"] = ["events", "{rate:.2f}"]
    two = rated().add_rate(rows=ANY, **words).add_rate("term", inside="class", **words)
    one = rated().add_rate("term", inside="class", rows=ANY, **words)
    assert content(one) == content(two)
    limited = rated().add_rate("term", inside="class", rows=ANY, at_least=3, **words)
    # 7 events in 400 days of Placebo, and in 500 days of Drug
    assert [cells for _, cells in only_page(limited).rows[1:3]] == [
        ["7", "7"], ["1.75", "1.40"],
    ]  # fmt: skip
    below = only_page(rated().add_rate("term", rows=ANY, **words))
    assert labels(below)[0] == ANY and rows(below, "term") == []


# ---- 100 % and who is at risk


@pytest.mark.parametrize("of", ["class", "term", "with_value"])
def test_a_100_percent_of_each_outer_value_stops(of: Any) -> None:
    words = {"inside": "class", "rows": ANY, **share_of(of)}
    stops(
        lambda: events().add_count("term", **words),
        "denominator", r'\.add_count\(rows="Any event", denominator="column_n"\)',
    )  # fmt: skip


def test_a_100_percent_of_the_column_itself_stops() -> None:
    stops(
        lambda: events().add_count("sev", rows=ANY, denominator_by="sev"),
        "denominator_by=",
    )
    whole = events(denominator="with_value")
    stops(
        lambda: whole.add_count("sev", rows=ANY), 'denominator="with_value"', "column_n"
    )


def test_a_risk_of_an_outer_value_stops() -> None:
    risk = {"Allergy": {"sex": "F"}}
    stops(
        lambda: events().add_count("term", inside="class", rows=ANY, at_risk=risk),
        "at_risk=", "Allergy", "step of its own",
    )  # fmt: skip


def test_a_cumulative_number_has_no_row_above_it() -> None:
    stops(
        lambda: worst().add_count("sev", rows=ANY, stats="cumulative n"),
        "cumulative", r'rows="Any event"',
    )  # fmt: skip


def test_the_row_can_have_a_risk_itself() -> None:
    """Women: S01 S02 | S05 S06 S07. All of them have an event."""
    risk = {ANY: {"sex": "F"}}
    page = only_page(worst().add_count("sev", rows=ANY, at_risk=risk, stats="n/N (%)"))
    assert row(page, ANY) == ["2/2 (100)", "3/3 (100)"]
    assert row(page, "MILD") == ["1/2 (50.0)", "0/3"]
    notes = [note for note in page.notes if "at risk" in note]
    assert len(notes) == 2 and all(note.startswith(ANY) for note in notes)
    made = events().add_count(
        "term", inside="class", rows=ANY, at_risk=risk, stats="n/N (%)"
    )
    page = only_page(made)
    assert row(page, ANY) == ["2/2 (100)", "3/3 (100)"]
    assert row(page, "Allergy") == ["3/4 (75.0)", "2/5 (40.0)"]


# ---- what else a table can do with the row


def many(data: Any = None) -> Any:
    """Everybody four times, so that a test has something to say."""
    people = pd.concat([SUBJECTS.assign(id=SUBJECTS["id"] + f"-{i}") for i in range(4)])
    own = ts.subject_data(people, id="id", by="arm", where={"safe": "Y"})
    if data is None:
        return own.table()
    return own.table(
        pd.concat([data.assign(id=data["id"] + f"-{i}") for i in range(4)])
    )


def p_of(table: Any, text: str) -> str:
    return row(only_page(table), text)[-1]


def p_values(table: Any) -> Any:
    numbers = table.numbers
    return numbers[numbers["kind"] == "p-value"].set_index("level")["value"]


def test_the_row_has_a_comparison_of_its_own() -> None:
    table = many(EVENTS).add_count("term", inside="class", rows=ANY)
    alone = (
        many(EVENTS).add_count(rows=ANY).add_comparison("p-value", reference="Placebo")
    )
    plain = table.add_comparison("p-value", reference="Placebo")
    fixed = table.add_comparison(
        "p-value", reference="Placebo", p_adjust="bonferroni", across="table"
    )
    assert p_of(plain, ANY) == p_of(fixed, ANY) == p_of(alone, ANY) != ""
    before, after = p_values(plain), p_values(fixed)
    assert len(before) == len(after) == 7  # the row, two classes, four terms
    assert after["Rash"] == pytest.approx(min(1.0, 6 * before["Rash"]))  # not of seven
    assert after[ANY] == pytest.approx(before[ANY])
    notes = " ".join(only_page(fixed).notes)
    assert "across the 6 p-values" in notes
    assert "The p-value of Any event is not adjusted." in notes


def test_the_p_value_of_the_column_stands_at_its_first_value() -> None:
    asked = {"where": {"age": ">=62"}}
    named = many().add_count("sex", **asked).add_comparison("p-value")
    both = many().add_count("sex", rows="Older", **asked).add_comparison("p-value")
    alone = many().add_count(rows="Older", **asked).add_comparison("p-value")
    assert p_of(both, "F") == only_page(named).rows[0][1][-1] != ""
    assert p_of(both, "Older") == p_of(alone, "Older") != ""
    assert p_of(both, "M") == ""


def test_the_row_is_found_by_its_text() -> None:
    table = events().add_count("term", inside="class", rows=ANY)
    said = str(table.explain(ANY, "Drug"))
    assert "Counts 4 subjects with 7 records" in said and "100 % is 5 subjects" in said
    numbers = table.numbers
    own = numbers[(numbers["level"] == ANY) & (numbers["statistic"] == "n")]
    assert own["value"].tolist() == [4, 4]
    assert own["column"].tolist() == ["", ""]
    exact = table.precision(percent=".0f", rows=ANY)
    assert row(only_page(exact), ANY) == ["4 (100)", "4 (80)"]
    assert row(only_page(exact), "Rash") == row(only_page(table), "Rash")


def test_an_empty_line_follows_the_row_as_after_each_block() -> None:
    table = events().add_count("term", inside="class", rows=ANY)
    for made, gap in ((table, 2), (table.theme("journal"), 1)):
        lines = str(made).splitlines()
        at = next(i for i, line in enumerate(lines) if line.startswith(ANY))
        assert lines[at + gap].startswith("Allergy")
        assert gap == 1 or not lines[at + 1].strip()


def test_the_missing_values_of_the_column_stand_beside_the_row() -> None:
    table = safety().table().add_count("race", rows="All subjects").add_missing()
    page = only_page(table)
    assert row(page, "All subjects") == ["1", "4 (100)", "5 (100)"]  # S04
    assert all(cells[0] == "" for _, cells in page.rows[1:])


def test_values_in_a_column_of_their_own() -> None:
    table = worst(layout="tabular").add_count("sev", rows=ANY)
    assert re.search(r"Any event +4 \(100\)", str(table))
    assert re.search(r"\n +MILD +2 \( 50\.0\)", str(table))


# ---- the text of a column has one place


@pytest.mark.parametrize("text", ["sev", "SEV", "Worst severity", "WORST severity "])
def test_the_name_of_the_column_stops(text: str) -> None:
    stops(
        lambda: worst().add_count("sev", rows=text),
        "adds a row", "labels=" + re.escape(f'{{"sev": "{text.strip()}"}}'),
    )  # fmt: skip


def test_the_name_of_an_outer_column_stops_and_of_a_rate() -> None:
    stops(
        lambda: events().add_count("term", inside="class", rows="body System"),
        re.escape('labels={"class": "body System"}'),
    )
    stops(
        lambda: events().add_rate("term", rows="Event", **DAYS),
        r"add_rate\(\)", re.escape('labels={"term": "Event"}'),
    )  # fmt: skip


def test_several_columns_stop() -> None:
    stops(
        lambda: safety().table().add_count("sex", "race", rows="Who"),
        re.escape('.add_count(rows="Who").add_count("sex", "race")'),
    )


@pytest.mark.parametrize("text", ["", "  "])
@pytest.mark.parametrize("step, words", [("add_count", {}), ("add_rate", DAYS)])
def test_an_empty_text_names_the_word_for_it(step: str, words: Any, text: str) -> None:
    make = getattr(events(), step)
    stops(lambda: make("term", rows=text, **words), step, "label=False")
    stops(lambda: make(rows=text, **words), "text of the row")


@pytest.mark.parametrize("text", [["x"], 5, True, {"a": "b"}], ids=str)
def test_what_is_no_text_stops(text: Any) -> None:
    stops(lambda: events().add_count("term", rows=text), "rows=", "dictionary")
    stops(lambda: events().add_count(rows=text), "rows=", "dictionary")
    stops(lambda: events().add_rate("term", rows=text, **DAYS), "rows=", "dictionary")
    words = {"value": "weight", "predictors": ["age"], "label": text}
    stops(
        lambda: ts.table(SUBJECTS, id="id").add_model("linear", **words),
        "label=", "text",
    )  # fmt: skip


# ---- label=False


def test_no_heading_above_the_values() -> None:
    people = safety().table(labels={"sex": "Sex", "race": "Race"})
    named = only_page(people.add_count("sex").add_count("race"))
    without = only_page(people.add_count("sex", label=False).add_count("race"))
    assert labels(named)[0] == "Sex"
    assert without.rows == named.rows[1:]


def test_no_heading_above_the_statistics() -> None:
    people = safety().table(labels={"age": "Age"})
    stats = ["n", "mean (sd)"]
    named = only_page(people.add_summary("age", stats=stats).add_count("sex"))
    without = people.add_summary("age", stats=stats, label=False).add_count("sex")
    assert labels(named)[0] == "Age"
    assert only_page(without).rows == named.rows[1:]
    assert only_page(without.add_missing()).rows[0][1][0] == "0"


def test_no_heading_above_rates_and_for_each_of_several_columns() -> None:
    both = only_page(safety().table().add_count("sex", "race", label=False))
    assert labels(both)[:3] == ["F", "M", "Asian"]
    words = {**DAYS, "stats": "events"}
    made = events().add_rate("sev", **words).add_rate("term", label=False, **words)
    assert "Event" not in labels(only_page(made))
    assert "Worst severity" in labels(only_page(made))


def test_no_line_of_the_outer_column_and_still_the_row() -> None:
    table = events(where={"serious": "Y"})
    words: Any = {"inside": "class", "rows": ANY, "stats": "n"}
    made = ts.concat({"Serious": table.add_count("term", label=False, **words)})
    found = labels(only_page(made))
    assert found[:3] == ["Serious", ANY, "Allergy"]


def test_what_the_cells_show_is_said_once() -> None:
    table = events(where={"serious": "Y"})
    made = ts.concat({
        "Serious": table.add_count("term", inside="class", rows=ANY, label=False),
        "Who": events().add_count("sev", stats="n"),
    })  # fmt: skip
    said = [label for label, _ in only_page(made).rows]
    assert said[:3] == ["Serious, n (%)", ANY, "Allergy"]


def test_label_false_says_nothing_without_a_line() -> None:
    table = events()
    stops(lambda: table.add_count(rows=ANY, label=False), "label=")
    stops(lambda: table.add_count("term", rows=ANY, label=False), "label=", ANY)
    stops(lambda: table.add_count(rows={"All": {}}, label=False), "label=")
    beside = safety().table(columns="arm", stats_in_columns=True)
    stops(lambda: beside.add_summary("age", label=False), "label=")


def test_rows_of_two_steps_stand_together_without_an_empty_line() -> None:
    """One step counts subjects, the next one events, and both stand in a section."""
    more = {"Number of events": {}, "Events of S01": {"id": "S01"}}

    def gaps(table: Any) -> list[bool]:
        lines = str(table).splitlines()
        at = next(i for i, x in enumerate(lines) if x.strip().startswith("Patients"))
        return [not line.strip() for line in lines[at : at + 5]]

    two = events(row_groups="class").add_count(rows="Patients")
    assert gaps(two.add_count(rows=more, stats="events"))[:3] == [False] * 3
    # A label is a heading, and rows with several statistics are blocks: set apart.
    assert gaps(two.add_count(rows=more, stats="events", label="Events"))[1]
    assert gaps(two.add_count(rows=more, stats=["events", "n (%)"]))[1]
