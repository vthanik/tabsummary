"""``counts``: each subject once in a line, and nothing that is left out in silence."""

import numpy as np
import pandas as pd
import polars as pl
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

ONCE = "Each subject is counted once in each row and can be in more than one row."

SUBJECTS = ts.subject_data(PEOPLE, id="id", by="arm")
TREE = {"group": "Class", "term": "Term"}
WORST = {**TREE, "grade": "Grade"}


def count(*what, **words):
    return SUBJECTS.counts(EVENTS, *(what or ("term",)), **words)


def printed(table):
    return {label.strip(): row(table, label.strip()) for label in labels(table)}


# ---- who counts


def test_a_subject_counts_once_in_every_line():
    found = count(TREE, top_rows={"Any": "any", "Events": "events", "None": "none"})
    cells = [r.cells for r in found._board.rows]
    assert list(zip(labels(found), cells, strict=True)) == [
        ("Any", {"A": "3 (75.0)", "B": "3 (75.0)"}),
        ("Events", {"A": "5", "B": "5"}),
        ("None", {"A": "1 (25.0)", "B": "1 (25.0)"}),
        ("Head", {"A": "2 (50.0)", "B": "3 (75.0)"}),
        ("  Ache", {"A": "2 (50.0)", "B": "2 (50.0)"}),
        ("  Dizzy", {"A": "0", "B": "1 (25.0)"}),
        ("Skin", {"A": "2 (50.0)", "B": "2 (50.0)"}),
        ("  Itch", {"A": "1 (25.0)", "B": "1 (25.0)"}),
        ("  Rash", {"A": "1 (25.0)", "B": "1 (25.0)"}),
    ]  # fmt: skip
    assert found._board.stub == "Class\n  Term"
    assert found.notes == (ONCE,)


def test_against_pandas_with_many_terms():
    rng = np.random.default_rng(3)
    people = pd.DataFrame({"id": range(200), "arm": rng.choice([*"XYZ"], 200)})
    events = pd.DataFrame(
        {"id": rng.integers(0, 200, 900), "term": rng.integers(0, 60, 900)}
    )
    events["term"] = "term " + events["term"].astype(str)
    events["group"] = "class " + (events["term"].str[5:].astype(int) % 7).astype(str)
    subjects = ts.subject_data(people, id="id", by="arm", total=True)
    found = subjects.counts(events, ["group", "term"]).numbers
    full = events.merge(people, on="id")
    full = pd.concat([full, full.assign(arm="Total")])
    size = people["arm"].value_counts().to_dict() | {"Total": 200}
    for column in ("group", "term"):
        want = full.groupby([column, "arm"])["id"].nunique()
        have = found[(found["column"] == column) & (found["statistic"] == "percent")]
        assert len(have) == 4 * events[column].nunique()
        for _, one in have.iterrows():
            n = want.get((one["level"], one["group"]), 0)
            assert (one["count"], one["out_of"]) == (n, size[one["group"]])
            assert one["value"] == pytest.approx(100 * n / size[one["group"]])


def test_events_count_rows():
    found = count(TREE).stats(categories="n (%) [events]")
    assert row(found, "Rash") == ["1 (25.0) [2]", "1 (25.0) [1]"]
    assert found.notes == (ONCE,)
    alone = count("term", across="stats").stats(categories=["n (%)", "events"])
    assert [c.label for c in alone._board.columns] == ["n (%)", "Events"] * 2
    assert row(alone, "Rash") == ["1 (25.0)", "2", "1 (25.0)", "1"]


def test_a_table_without_subjects_counts_rows_and_says_so():
    found = ts.counts(EVENTS, "term")
    assert row(found, "Rash") == ["3 (30.0)"]
    assert "Each row of the data is counted as one subject." in found.notes
    assert "Each row of the data is counted as one subject." not in count().notes


def test_who_has_no_event_must_be_known():
    with pytest.raises(InputError, match=r"out_of=: give the table with all subjects"):
        ts.counts(EVENTS, "term", id="id")
    found = ts.counts(EVENTS, "term", id="id", by="arm", out_of=PEOPLE)
    assert row(found, "Rash") == row(count(), "Rash")


def test_the_subjects_themselves_can_be_counted():
    found = SUBJECTS.counts({"grade": "Grade"})
    assert row(found, "low") == ["2 (50.0)", "2 (50.0)"]


def test_no_event_at_all_still_prints_the_table():
    with pytest.warns(SummaryWarning, match="so the count is 0"):
        found = count("term", where={"term": "Cough"})
    assert labels(found) == ["Any event"]
    assert row(found, "Any event") == ["0", "0"]
    assert [c.count for c in found._board.columns] == [4, 4]
    empty = SUBJECTS.counts(EVENTS.iloc[:0], "term", levels={"term": ["Rash"]})
    assert row(empty, "Rash") == ["0", "0"]


# ---- flags=


def test_one_line_for_each_question():
    found = count(
        flags={"Any": {}, "Serious": {"serious": "Y"}, "Yes or not known":
               {"serious": ["Y", None]}, "Grade 2 or more": {"grade": ">=2"}},
    )  # fmt: skip
    found = SUBJECTS.counts(EVENTS, flags=found._ask.options["flags"])
    assert printed(found) == {
        "Any": ["3 (75.0)", "3 (75.0)"],
        "Serious": ["1 (25.0)", "1 (25.0)"],
        "Yes or not known": ["2 (50.0)", "1 (25.0)"],
        "Grade 2 or more": ["1 (25.0)", "3 (75.0)"],
    }
    assert "Yes or not known: includes 1 subject with missing serious." in found.notes


def test_terms_below_a_flag():
    found = count("term", flags={"High": {"grade": ">=3"}, "Low": {"grade": 1}})
    assert labels(found) == ["High", "  Ache", "  Rash", "Low", "  Ache", "  Itch",
                             "  Rash"]  # fmt: skip
    assert row(found, "High > Rash") == ["1 (25.0)", "0"]
    assert row(found, "Low > Rash") == ["1 (25.0)", "0"]


def test_a_flag_stays_if_its_terms_are_rare():
    found = count("term", flags={"Any": {}}, at_least=3)
    assert labels(found) == ["Any"]
    found = SUBJECTS.counts(
        EVENTS, flags={"Any": {}, "Dizzy": {"term": "Dizzy"}}, at_least=2
    )
    assert labels(found) == ["Any"]


# ---- the highest level


def test_a_subject_counts_at_the_highest_level_only():
    found = count(WORST, highest="grade", top_rows={"Any": "any"})
    assert labels(found) == [
        "Any", "    1", "    2", "    3", "    Missing",
        "Head", "    1", "    2", "    3", "    Missing",
        "  Ache", "    1", "    2", "    3", "    Missing",
        "  Dizzy", "    1", "    2", "    3",
        "Skin", "    1", "    2", "    3",
        "  Itch", "    1", "    2", "    3",
        "  Rash", "    1", "    2", "    3",
    ]  # fmt: skip
    assert row(found, "Any > 3") == ["1 (25.0)", "1 (25.0)"]
    assert row(found, "Any > 1") == ["1 (25.0)", "0"]
    assert row(found, "Any > Missing") == ["1 (25.0)", "0"]
    assert row(found, "Skin > 3") == ["1 (25.0)", "0"]
    assert "Each subject is counted at the highest Grade." in found.notes


@pytest.mark.parametrize("word", ["highest", "lowest"])
def test_the_levels_add_up_to_their_line(word):
    f = count(WORST, **{word: "grade"}).numbers
    f = f[f["statistic"] == "n"]
    lines = f[f["column"] != "grade"]
    for _, one in lines.iterrows():
        path = " > ".join(x for x in (one["within"], one["level"]) if x)
        parts = f[(f["column"] == "grade") & (f["within"] == path)]
        assert parts[parts["group"] == one["group"]]["value"].sum() == one["value"]


def test_the_lowest_level():
    found = count(WORST, lowest="grade")
    assert row(found, "Rash > 1") == ["1 (25.0)", "0"]
    assert row(found, "Rash > 3") == ["0", "0"]
    assert "Each subject is counted at the lowest Grade." in found.notes


def test_levels_that_overlap():
    levels = {"grade": {"Any": [1, 2, 3], "2 or more": [2, 3], "3": 3}}
    found = count({"grade": "Grade"}, highest="grade", levels=levels)
    assert row(found, "Any") == ["2 (50.0)", "3 (75.0)"]
    assert row(found, "2 or more") == ["1 (25.0)", "3 (75.0)"]
    assert row(found, "3") == ["1 (25.0)", "1 (25.0)"]


def test_a_text_needs_an_order():
    words = {1: "mild", 2: "severe", 3: "deadly"}
    events = EVENTS.assign(word=EVENTS["grade"].map(words))
    ask = {"term": "Term", "word": "Word"}
    with pytest.raises(
        InputError, match=r"order of word is not known.*levels=\{'word'"
    ):
        SUBJECTS.counts(events, ask, highest="word")
    levels = {"word": ["mild", "severe", "deadly"]}
    found = SUBJECTS.counts(events, ask, highest="word", levels=levels)
    assert row(found, "Rash > deadly") == ["1 (25.0)", "0"]
    ranked = events.assign(wordN=events["grade"])
    found = SUBJECTS.counts(ranked, ask, highest="word")
    assert row(found, "Rash > deadly") == ["1 (25.0)", "0"]
    kind = pd.CategoricalDtype([*words.values()])
    typed = events.assign(word=events["word"].astype(kind))
    found = SUBJECTS.counts(typed, ask, highest="word")
    assert row(found, "Rash > deadly") == ["1 (25.0)", "0"]


def test_the_highest_without_showing_it():
    """A subject counts in the flag only with the event of its highest grade."""
    found = count(
        "term", highest="grade", flags={"Ache is the worst": {"term": "Ache"}}
    )
    assert row(found, "Ache is the worst") == ["1 (25.0)", "1 (25.0)"]


def test_grades_beside_each_other():
    found = count({"term": "Term", "grade": "Grade"}, highest="grade", across="levels")
    assert [c.label for c in found._board.columns] == ["1", "2", "3", "Missing"] * 2
    assert found.cell("Rash", "A | 3") == "1 (25.0)"
    assert found.cell("Ache", "A | Missing") == "1 (25.0)"
    assert found._board.stub == "Term"
    plain = count({"term": "Term", "grade": "Grade"}, across="levels")
    assert plain._board.stub == "Term"  # not "Term\n  Grade"
    assert plain.cell("Rash", "A | 1") == "1 (25.0)"
    assert plain.cell("Rash", "A | 3") == "1 (25.0)"  # both, without highest=
    assert plain.cell("Ache", "A | Missing") == "1 (25.0)"
    one = count({"grade": "Grade"}, highest="grade", across="levels")
    assert row(one, "Grade")[:4] == ["1 (25.0)", "0", "1 (25.0)", "1 (25.0)"]
    with pytest.raises(InputError, match="needs one more column"):
        count("term", across="levels")


def test_the_heading_names_the_column_of_the_highest_level():
    found = count({"grade": "Worst grade"}, highest="grade")
    assert found._board.stub == "Worst grade"
    assert "Worst grade" in repr(found).split("\n")[3]
    both = count({"term": "Term", "grade": "Grade"}, highest="grade")
    assert both._board.stub == "Term\n  Grade"
    assert both._board.heads == ["Term", "Grade"]


def test_the_note_never_shows_a_name_that_the_table_does_not_show():
    once = "Each subject is counted at the highest"
    found = count({"grade": "Subjects with"}, highest="grade")
    assert f"{once} level." in found.notes
    assert f"{once} grade." in count("grade", highest="grade").notes
    named = count({"grade": "Subjects with"}, highest="grade", labels={"grade": "G"})
    assert f"{once} G." in named.notes


def test_a_highest_that_changes_nothing_stops():
    for word in ("highest", "lowest"):
        with pytest.raises(InputError, match=rf"{word}=: grade is not one of the col"):
            count("term", **{word: "grade"})


@pytest.mark.parametrize(
    ("words", "say"),
    [
        ({"highest": "grade", "lowest": "grade"}, "not both"),
        ({"highest": "Grade"}, "Did you mean 'grade'"),
    ],
)
def test_wrong_extremes_stop(words, say):
    with pytest.raises(InputError, match=say):
        count(WORST, **words)
    with pytest.raises(InputError, match="must be the last of the columns"):
        count({"grade": "Grade", "term": "Term"}, highest="grade")


def test_values_on_both_sides_of_zero_have_no_highest():
    events = EVENTS.assign(grade=[-1, 3, 2, 1, None, 2, 1, 3, 2, 2])
    with pytest.raises(InputError, match="below and above 0"):
        SUBJECTS.counts(events, {"term": "T", "grade": "G"}, highest="grade")


def test_levels_say_which_change_is_the_highest():
    events = EVENTS.assign(grade=[-10, 40, 20, 35, None, 20, -10, 50, 20, 20])
    levels = {"grade": {"30 or less": "<=30", "Above 30": ">30"}}
    found = SUBJECTS.counts(events, "grade", highest="grade", levels=levels)
    worst = events.groupby("id")["grade"].max()  # the same by hand
    arm = SUBJECTS._people.table.native.set_index("id").iloc[:, 0]
    for group in ("A", "B"):
        own = worst[[i for i in worst.index if arm.get(i) == group]]
        assert found.stats("n").cell("Above 30", group) == str((own > 30).sum())
        assert found.stats("n").cell("30 or less", group) == str((own <= 30).sum())
    grades = {"grade": {"0": [0], "Grade 1": [-1, 1], "Grade 2 or 3": [-3, -2, 2, 3]}}
    events = EVENTS.assign(grade=[-3, 1, 1, 1, None, 2, 1, 3, 2, 2])
    found = SUBJECTS.counts(events.head(2), "grade", highest="grade", levels=grades)
    assert found.stats("n").cell("Grade 2 or 3", "A") == "1"
    turned = {"grade": {"Above 30": ">0", "30 or less": "<=0"}}
    with pytest.raises(InputError, match="from the lowest to the highest"):
        SUBJECTS.counts(events, "grade", highest="grade", levels=turned)


# ---- what 100% is


def test_what_100_percent_is():
    any_event = count("term", percent_of="any event", top_rows={"Any": "any"})
    assert row(any_event, "Any") == ["3 (75.0)", "3 (75.0)"]  # of the whole group
    assert row(any_event, "Rash") == ["1 (33.3)", "1 (33.3)"]
    of_row = count("term", percent_of="row")
    assert row(of_row, "Ache") == ["2 (50.0)", "2 (50.0)"]
    assert row(of_row, "Dizzy") == ["0", "1 (100)"]


def test_100_percent_is_the_line_above():
    found = count(TREE, percent_of="group", levels={"term": ["Rash", "Ache", "Cough"]})
    by_group = SUBJECTS.counts(
        EVENTS.rename(columns={"group": "class"}), {"class": "Class", "term": "Term"},
        percent_of="class", levels={"term": ["Rash", "Ache", "Cough"]},
    ).stats(categories="n/N (%)")  # fmt: skip
    assert row(found, "Skin > Rash") == ["1 (25.0)", "1 (25.0)"]
    assert row(by_group, "Skin > Rash") == ["1/2 (50.0)", "1/2 (50.0)"]
    assert row(by_group, "Head > Cough") == ["0/2", "0/3"]  # nobody, of that class
    assert "Percentages are based on subjects with the same Class." in by_group.notes


def test_100_percent_is_a_part_of_the_subjects():
    """Women and men: everybody of that sex, not only those with an event."""
    found = count("term", within="sex", percent_of="sex").stats(categories="n/N (%)")
    assert row(found, "F > Rash") == ["1/2 (50.0)", "1/2 (50.0)"]
    assert row(found, "M > Itch") == ["1/2 (50.0)", "1/2 (50.0)"]


def test_100_percent_must_be_clear():
    """A term that only one woman had must not be divided by the women."""
    with pytest.raises(InputError, match=r"'Ache' has more than one sex.*within='sex'"):
        count("term", percent_of="sex")
    with pytest.raises(InputError, match=r"'Ache' has more than one grade"):
        count("term", percent_of="grade")
    with pytest.raises(InputError, match="The lines have more than one term"):
        SUBJECTS.counts(EVENTS, flags={"Any": {}}, percent_of="term")
    with pytest.raises(InputError, match=r"percent_of=: 'arms' is not known"):
        count("term", percent_of="arms")


def test_100_percent_is_only_who_can_have_it():
    found = count("term", at_risk={"Itch": {"sex": "M"}}).stats(categories="n/N (%)")
    assert row(found, "Itch") == ["1/2 (50.0)", "1/2 (50.0)"]
    assert row(found, "Rash") == ["1/4 (25.0)", "1/4 (25.0)"]
    assert "Itch: percentages are based only on subjects with sex = M." in found.notes
    # the same from the data, if the subjects do not have the column
    own = count("term", at_risk={"Rash": {"serious": ["N"]}}).stats(
        categories="n/N (%)"
    )
    assert row(own, "Rash") == ["1/2 (50.0)", "1/2 (50.0)"]
    assert "Rash: percentages are based only on subjects with serious = N." in own.notes


@pytest.mark.parametrize(
    ("risk", "say"),
    [
        ({"Itsh": {"sex": "M"}}, "Did you mean 'Itch'"),
        ({"Itch": {"Sex": "M"}}, "no column 'Sex'"),
        ({"Itch": "M"}, "is a dictionary"),
        (["Itch"], "at_risk=: write"),
    ],
)
def test_wrong_risk_stops(risk, say):
    with pytest.raises(InputError, match=say):
        count("term", at_risk=risk)


# ---- which lines, in which order


def test_the_most_frequent_first_and_then_from_a_to_z():
    assert labels(count("term")) == ["Ache", "Itch", "Rash", "Dizzy"]
    assert labels(count("term", sort="alphabet")) == ["Ache", "Dizzy", "Itch", "Rash"]
    assert labels(count("term", sort="A"))[-1] == "Dizzy"
    assert labels(count("term", sort="events")) == ["Ache", "Rash", "Itch", "Dizzy"]
    assert labels(count("term", sort=["B", "events"])) == [
        "Ache", "Rash", "Itch", "Dizzy",
    ]  # fmt: skip


def test_an_order_for_each_column():
    numbered = EVENTS.assign(place=EVENTS["group"].map({"Skin": 1, "Head": 2}))
    found = SUBJECTS.counts(numbered, TREE, sort={"group": "place", "term": "alphabet"})
    assert labels(found) == ["Skin", "  Itch", "  Rash", "Head", "  Ache", "  Dizzy"]


def test_what_you_name_always_prints_in_your_order():
    levels = {"term": ["Rash", "Cough", "Ache"]}
    found = count("term", levels=levels)
    assert labels(found) == ["Rash", "Cough", "Ache"]
    assert row(found, "Cough") == ["0", "0"]
    said = "3 records of 2 subjects with another value of term (Dizzy, Itch)."
    assert f"Not shown: {said}" in found.notes
    # sort= for this column says more than levels=
    assert labels(count("term", levels=levels, sort={"term": "alphabet"})) == [
        "Ache", "Cough", "Rash",
    ]  # fmt: skip


@pytest.mark.parametrize(
    "sort", ["C", ["A", "x"], [], 3, {"term": "x"}, {"grade": "A"}]
)
def test_an_unknown_order_stops(sort):
    with pytest.raises(InputError, match="sort=:"):
        count("term", sort=sort)


def test_only_the_frequent_lines():
    found = count(TREE, at_least="50%")
    assert labels(found) == ["Head", "  Ache"]
    # A class with 50% but no such term is not shown, so the note names the terms.
    assert "Term: rows with at least 50% in any group are shown." in found.notes
    assert labels(count("term", at_least=2)) == ["Ache"]
    assert (
        "Rows with at least 2 subjects in any group are shown."
        in count("term", at_least=2).notes
    )
    assert labels(count("term", at_least="25%")) == labels(count("term"))  # the limit
    assert labels(count({"grade": "G"}, highest="grade", at_least=2)) == ["2"]
    # no term is so frequent, but the table still says how many had any event
    rare, every = count("term", at_least=9), count("term", top_rows={"Any": "any"})
    assert labels(rare) == ["Any event"]
    assert row(rare, "Any event") == row(every, "Any")
    assert row(rare, "Any event") != ["0", "0"]


@pytest.mark.parametrize("wrong", ["5", 0.05, True, "5 percent"])
def test_a_wrong_limit_stops(wrong):
    with pytest.raises(InputError, match='write "5%" or a number'):
        count("term", at_least=wrong)


# ---- missing=


def test_the_line_of_the_missing_values_comes_last():
    events = EVENTS.assign(term=[None, *EVENTS["term"][1:]])
    found = SUBJECTS.counts(events, "term", sort="alphabet")
    assert labels(found)[-1] == "Missing"
    named = SUBJECTS.counts(events, TREE, missing="Not coded")
    assert row(named, "Skin > Not coded") == ["1 (25.0)", "0"]
    hidden = SUBJECTS.counts(events, "term", missing=False)
    assert "Missing" not in labels(hidden)
    assert "term: missing in 1 subject." in hidden.notes
    with pytest.raises(InputError, match="missing=: write the name"):
        SUBJECTS.counts(events, "term", missing=None)


def test_a_class_without_known_terms_has_no_line_below():
    events = EVENTS.assign(term=EVENTS["term"].where(EVENTS["group"] == "Skin"))
    assert labels(SUBJECTS.counts(events, TREE)) == ["Head", "Skin", "  Itch", "  Rash"]


# ---- within=


def test_blocks():
    found = count("term", within="serious")
    assert labels(found) == ["N", "  Ache", "  Itch", "  Rash", "  Dizzy", "Y",
                             "  Ache", "  Rash"]  # fmt: skip
    assert row(found, "Y > Rash") == ["1 (25.0)", "0"]
    assert "Excluded: 1 subject with missing serious." in found.notes


# ---- wrong calls


@pytest.mark.parametrize(
    ("call", "say"),
    [
        (lambda: count("terms"), "Did you mean 'term'"),
        (lambda: SUBJECTS.counts(EVENTS), "Name at least one column"),
        (lambda: count("term", top_rows={"Any": "all"}), "must be one of 'any'"),
        (lambda: count("term", top_rows=["any"]), "top_rows=: write"),
        (lambda: count("term", across="stat"), "must be one of 'stats', 'levels'"),
        (lambda: count("term").stats({"term": "mean"}), "term, which has categories"),
        (lambda: count("term").stats({"term": len}), "needs numbers"),
        (lambda: count("term").p_values("t test"), "does not fit this table"),
    ],
)
def test_what_stops(call, say):
    with pytest.raises(InputError, match=say):
        call()


# ---- one row of the table, and the other library


def test_the_rows_behind_a_cell():
    found = count(WORST, highest="grade")
    behind = found.rows_behind("Rash > 3", "A")
    assert behind[["id", "term", "grade"]].to_numpy().tolist() == [[1, "Rash", 3]]
    assert len(found.rows_behind("Skin", "A")) == 3


def test_polars_gives_the_same():
    words = {"highest": "grade", "top_rows": {"Any": "any"}, "at_least": "25%"}
    a = count(WORST, **words)
    b = ts.subject_data(pl.from_pandas(PEOPLE), id="id", by="arm").counts(
        pl.from_pandas(EVENTS), WORST, **words
    )
    assert str(a) == str(b)
    assert a.numbers["value"].tolist() == b.numbers["value"].to_list()


def test_the_rows_are_searched_once_for_each_term_and_not_again_in_each_class(
    monkeypatch,
):
    """100,000 events with 1,000 terms in 25 classes took five seconds."""
    from tabsummary._groups import Level

    asked, look = [], Level.mask.fget
    monkeypatch.setattr(Level, "mask", property(lambda s: asked.append(1) or look(s)))
    size = 400
    events = pd.DataFrame({"id": [1 + i % 8 for i in range(size)]})
    events["group"] = [f"G{i % 10}" for i in range(size)]
    events["term"] = [f"T{i % 200}" for i in range(size)]
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    found = people.counts(events, ["group", "term"])
    assert len(labels(found)) == 210
    assert len(asked) < 2 * 210
    asked.clear()
    found.stats(categories="n")
    assert len(asked) < 10  # a step counts nothing again
