"""Calls that once printed a wrong table without a word."""

import pandas as pd
import pytest

import tabsummary as ts

XY = {"arm": ["A"] * 4 + ["B"] * 4, "x": [1, 2, 3, 5, 4, 6, 7, 9]}


def cell(table, row, column):
    """The text of one cell, found by the names that the reader sees."""
    frame = table.frame
    line = frame[frame.iloc[:, 0].str.strip() == row]
    assert len(line) == 1, frame
    return str(line[column].iloc[0]).strip()


def trial(ordered=None):
    people = pd.DataFrame({"id": [1, 2, 3], "arm": ["A", "A", "B"]})
    events = pd.DataFrame(
        {
            "id": [1, 1, 2, 3],
            "t": ["x"] * 4,
            "sev": ["LOW", "HIGH", "MEDIUM", "LOW"],
        }
    )
    return people, events


def test_p_value_stands_behind_its_own_comparison():
    df = pd.DataFrame(
        {
            "arm": ["Drug A"] * 4 + ["Drug A + B"] * 4 + ["Drug B"] * 4,
            "x": [1, 2, 3, 5, 2, 4, 6, 7, 4, 6, 7, 9],
        }
    )
    table = ts.summary(df, ["x"], by="arm").stats("mean").compare("all pairs")
    columns = table.p_values("t test")._board.columns
    effects = [i for i, c in enumerate(columns) if c.role == "effect"]
    assert len(effects) == 3
    for i in effects:
        after = columns[i + 1]
        assert after.role == "p"
        assert after.key == f"p, {columns[i].group.key} and {columns[i].ref.key}"


def test_unordered_category_is_no_order_of_severity():
    people, events = trial()
    events["sev"] = events["sev"].astype("category")
    with pytest.raises(ts.InputError, match="order of sev is not known"):
        ts.counts(events, ["t", "sev"], by="arm", id="id", out_of=people, highest="sev")


def test_ordered_category_is_an_order_of_severity():
    people, events = trial()
    events["sev"] = pd.Categorical(
        events["sev"], ["LOW", "MEDIUM", "HIGH"], ordered=True
    )
    table = ts.counts(
        events, ["t", "sev"], by="arm", id="id", out_of=people, highest="sev"
    )
    assert cell(table, "HIGH", "A") == "1 (50.0)"
    assert cell(table, "LOW", "A") == "0"


@pytest.mark.parametrize("numbers", [[1, 3, None, 1], [1, 3, 2, 2]])
def test_numbers_that_do_not_fit_give_no_order_of_severity(numbers):
    people, events = trial()
    events["sevN"] = numbers
    with pytest.raises(ts.InputError, match="order of sev is not known"):
        ts.counts(events, ["t", "sev"], by="arm", id="id", out_of=people, highest="sev")


@pytest.mark.parametrize(
    "want", [["Y", None], {"Y", None}, ("Y", float("nan")), float("nan")]
)
def test_missing_is_asked_for_in_every_way(want):
    df = pd.DataFrame({"arm": ["A"] * 5, "x": ["Y", None, "N", "N", "N"]})
    table = ts.summary(df, by="arm", flags={"f": {"x": want}})
    asked = 2 if isinstance(want, list | set | tuple) else 1
    assert cell(table, "f, n (%)", "A") == f"{asked} ({asked * 20}.0)"


def test_across_stats_puts_each_number_under_its_heading():
    people, events = trial()
    table = ts.counts(
        events,
        {"t": "T"},
        by="arm",
        id="id",
        out_of=people,
        across="stats",
        top_rows={"Any": "any"},
    ).stats({"t": ["events", "n (%)"]})
    made = table._board
    keys = {c.key: c.label for c in made.columns}
    top = next(r for r in made.rows if r.label == "Any")
    for key, text in top.cells.items():
        if "%" in keys[key]:
            assert text.strip() in {"2 (100)", "1 (100)"}
        else:
            assert "(" not in text


def test_n_of_a_block_counts_only_the_block():
    df = pd.DataFrame(
        {
            "t": range(1, 21),
            "e": [1] * 20,
            "arm": ["A", "B"] * 10,
            "sex": ["F"] * 10 + ["M"] * 10,
        }
    )
    table = ts.survival(df, time="t", event={"e": 1}, by="arm", within="sex")
    text = str(table.stats("events/N (%)"))
    assert "5/5 (100)" in text and "/10" not in text


def test_levels_beside_each_other_need_one_value_each():
    df = pd.DataFrame(
        {"id": [1, 1, 2, 3], "arm": ["A", "A", "A", "B"], "x": ["u", "v", "v", "u"]}
    )
    with pytest.raises(ts.InputError, match="has 2 values"):
        ts.summary(df, ["x"], by="arm", id="id", across="levels")


def test_levels_beside_each_other_tell_what_is_not_shown():
    df = pd.DataFrame({"arm": ["A", "A", "B"], "x": ["u", "w", "v"]})
    table = ts.summary(df, ["x"], by="arm", across="levels", levels={"x": ["u", "v"]})
    assert any("another value of x (w)" in n for n in table.notes)


def test_survival_does_not_drop_people_without_an_event():
    df = pd.DataFrame(
        {"t": range(1, 9), "e": ["Y", None] * 4, "arm": ["A", "B", "B", "A"] * 2}
    )
    with pytest.raises(ts.InputError, match='empty="no"'):
        ts.survival(df, time="t", event={"e": "Y"}, by="arm")
    table = ts.survival(df, time="t", event={"e": "Y"}, by="arm", empty="no")
    assert cell(table, "Events, n (%)", "A") == "2 (50.0)"


def test_no_value_sign_is_not_searched_in_numbers():
    df = pd.DataFrame({"arm": ["A"] * 3 + ["B"] * 3, "x": [1, 2, 3, 4, 5, 7]})
    for sign in ("-", ""):
        table = (
            ts.summary(df, ["x"], by="arm")
            .stats("mean (sd)", no_value=sign)
            .compare("B")
        )
        assert not any("not estimable" in n for n in table.notes), table.notes


def test_no_value_note_stays_when_it_is_printed():
    df = pd.DataFrame({"arm": ["A", "B"], "x": [1, 2]})
    table = ts.summary(df, ["x"], by="arm").stats("mean (sd)").compare("B")
    assert "NE, not estimable" in table.notes[-1]


def test_shell_text_with_percent_sign_in_a_comparison():
    df = pd.DataFrame({"arm": ["A"] * 4 + ["B"] * 4, "x": ["Y", "N"] * 3 + ["Y", "Y"]})
    base = ts.summary(df, by="arm", flags={"f": {"x": "Y"}})
    one = base.precision(percent="xx.x%").compare("B")
    two = base.precision(percent=".1%").compare("B")
    assert str(one) == str(two)


def test_nobody_left():
    df = pd.DataFrame({"id": [1, 2], "x": ["a", "b"]})
    ae = pd.DataFrame({"id": [1], "t": ["x"]})
    table = ts.subject_data(df, id="id", where={"id": 1, "x": "b"}).counts(
        ae, {"t": "T"}
    )
    assert "0" in str(table)


def test_large_values_keep_their_own_decimals():
    df = pd.DataFrame({"arm": ["A", "A"], "x": [123456.1, 123456.2]})
    table = ts.summary(df, ["x"], by="arm").stats("min").precision("data")
    assert "123456.1" in str(table) and "123456.10" not in str(table)


def test_combine_takes_one_measure():
    df = pd.DataFrame({"arm": ["A", "A", "B", "B"], "x": [1, 2, 3, 5]})
    both = ts.combine({"a": ts.summary(df, ["x"], by="arm")})
    with pytest.raises((TypeError, ts.InputError)):
        both.compare("B", "difference (ci)", "junk")


def test_ci_in_capitals_keeps_its_heading():
    df = pd.DataFrame({"arm": ["A", "A", "B", "B"], "x": [1, 2, 3, 5]})
    table = ts.summary(df, ["x"], by="arm")
    assert str(table.compare("B", "difference (CI)")) == str(
        table.compare("B", "difference (ci)")
    )


def test_the_same_note_for_values_not_shown():
    values = [f"v{i}" for i in range(1, 7)]
    df = pd.DataFrame({"id": range(12), "arm": ["A", "B"] * 6, "x": values * 2, "w": 1})
    levels = {"x": ["v4"]}
    said = {
        next(n for n in t.notes if "Not shown" in n)
        for t in (
            ts.summary(df, ["x"], by="arm", levels=levels),
            ts.counts(df, ["x"], by="arm", id="id", out_of=df, levels=levels),
            ts.crosstab(df, rows="x", columns="arm", levels=levels),
            ts.over_time(df, "x", time="w", by="arm", id="id", levels=levels),
        )
    }
    assert said == {"Not shown: 10 subjects with another value of x (v1, v2, v3, ...)."}


def test_one_row_without_a_time():
    df = pd.DataFrame(
        {"t": [1, 2, None, 4], "e": [1, 1, 1, 0], "arm": ["A", "A", "B", "B"]}
    )
    notes = ts.survival(df, time="t", event={"e": 1}, by="arm").notes
    assert any("1 subject with missing" in n for n in notes) and not any(
        "1 rows" in n for n in notes
    )


def test_tukey_without_a_comparison_says_what_is_needed():
    df = pd.DataFrame({"arm": list("AABBCC"), "x": [1, 2, 3, 5, 4, 7]})
    with pytest.raises(ts.InputError, match=r"\.compare\("):
        ts.summary(df, ["x"], by="arm").p_values(correct_for="tukey")


def test_a_finished_fit_has_one_kind_of_test():
    df = pd.DataFrame({"y": [0, 1, 0, 1, 1, 0, 1, 1], **XY})
    fit = ts.stat.logistic(df["y"], {"x": df["x"]})
    ts.model(fit).p_values("wald")
    with pytest.raises(ts.InputError, match="has Wald chi-square"):
        ts.model(fit).p_values("likelihood ratio")


def test_confidence_of_a_finished_fit():
    df = pd.DataFrame({"y": [0, 1, 0, 1, 1, 0, 1, 1], **XY})
    fit = ts.stat.logistic(df["y"], {"x": df["x"]}, confidence=0.9)
    assert "90% CI" in str(ts.model(fit))
    with pytest.raises(ts.InputError, match="has 90% intervals"):
        ts.model(fit, confidence=0.95)


def test_who_is_a_subject_holds_for_out_of_too():
    people = pd.DataFrame(
        {"id": [1, 2, 3], "arm": ["A", "A", "A"], "saf": ["Y", "Y", "N"]}
    )
    events = pd.DataFrame({"id": [1, 3], "t": ["x", "x"]})
    safety = ts.subject_data(people, id="id", by="arm", where={"saf": "Y"})
    assert cell(safety.counts(events, {"t": "T"}), "x", "A") == "1 (50.0)"
    again = safety.counts(events, {"t": "T"}, out_of=people)
    assert cell(again, "x", "A") == "1 (50.0)"
    short = safety.counts(events, {"t": "T"}, out_of=people[["id", "arm"]])
    assert cell(short, "x", "A") == "1 (50.0)"


def test_order_that_the_user_gave_stays_without_the_word_ordered():
    arms = ["Placebo", "Low", "High"]
    df = pd.DataFrame({"arm": pd.Categorical(arms, arms), "x": [1, 2, 3]})
    assert [c.key for c in ts.summary(df, ["x"], by="arm")._board.columns] == arms


def test_weeks_as_a_category_go_by_number_and_keep_the_unused_one():
    weeks = pd.Series(["Week 12", "Week 4", "Week 12"])
    kind = pd.CategoricalDtype(["Week 12", "Week 24", "Week 4"])
    for week, want in (
        (weeks.astype("category"), ["Week 4", "Week 12"]),
        (weeks.astype(kind), ["Week 4", "Week 12", "Week 24"]),
    ):
        table = ts.summary(
            pd.DataFrame({"week": week, "x": [1, 2, 3]}), ["x"], by="week"
        )
        assert [c.key for c in table._board.columns] == want


CHANGE = {"Up to 30": "<=30", "Above 30, up to 60": ">30, <=60", "Above 60": ">60"}
WIDE = {"Any": ">-999"}


@pytest.mark.parametrize("word", ["highest", "lowest"])
@pytest.mark.parametrize("across", [None, "levels"])
@pytest.mark.parametrize("levels", [WIDE | CHANGE, CHANGE | WIDE, CHANGE], ids=len)
def test_a_wide_class_does_not_change_who_is_the_highest(levels, across, word):
    # The file does not stand in the order of the numbers: that was the order used.
    change = [40, -5, 70, 12, 33, -20, 61, 5, 31, -7, 65, 2]
    events = pd.DataFrame({"id": [1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 5, 5], "c": change})
    people = pd.DataFrame({"id": [*range(1, 7)], "arm": ["A", "A", "A", "B", "B", "B"]})
    found = ts.counts(
        events, {"c": "Change"}, id="id", by="arm", out_of=people, levels={"c": levels},
        across=across, **{word: "c"},
    ).stats("n")  # fmt: skip
    of = events.groupby("id")["c"].max() if word == "highest" else None
    of = events.groupby("id")["c"].min() if of is None else of
    arm = people.set_index("id")["arm"]
    for group in ("A", "B"):
        own = of[of.index.map(arm) == group]
        want = {
            "Any": len(own),
            "Up to 30": (own <= 30).sum(),
            "Above 30, up to 60": ((own > 30) & (own <= 60)).sum(),
            "Above 60": (own > 60).sum(),
        }
        for name in levels:
            place = (name, group) if across is None else ("Change", f"{group} | {name}")
            assert found.cell(*place) == str(want[name]), name


def test_cumulative_numbers_and_at_least_with_a_wide_class():
    events = pd.DataFrame({"id": [1, 1, 2, 3, 3, 4], "c": [40, -5, 70, 12, 33, -20]})
    people = pd.DataFrame({"id": [*range(1, 11)]})
    of = {"id": "id", "out_of": people, "highest": "c"}  # highest: 40, 70, 33, -20
    levels = {"c": CHANGE | WIDE}
    table = ts.counts(events, "c", **of, levels=levels).stats(["n", "cumulative n"])
    lines = [x.strip() for x in table.frame["All"] if str(x).strip()]
    assert lines == ["1", "1", "2", "3", "1", "4", "4", "4"]
    table = ts.counts(events, "c", **of, levels={"c": WIDE | CHANGE}, at_least="20%")
    assert table.stats("n").frame["label"].tolist() == ["Any", "Above 30, up to 60"]


def test_a_wide_class_of_words_does_not_change_who_is_the_highest():
    people, events = trial()
    events = events.assign(sev=["HIGH", "LOW", "MEDIUM", "LOW"])  # HIGH stands first
    levels = {"Any": ["LOW", "MEDIUM", "HIGH"], "Medium": "MEDIUM", "High": "HIGH"}
    table = ts.counts(
        events, "sev", id="id", by="arm", out_of=people, highest="sev",
        levels={"sev": levels},
    ).stats("n")  # fmt: skip
    assert [table.cell(name, "A") for name in levels] == ["2", "1", "1"]


def test_a_wide_class_at_the_end_still_lets_the_wrong_order_stop():
    events = pd.DataFrame({"id": [1, 1], "c": [-5, 40]})
    people = pd.DataFrame({"id": [1]})
    for wide in (
        WIDE | {"Up": ">0", "Down": "<=0"},
        {"Up": ">0", "Down": "<=0"} | WIDE,
    ):
        with pytest.raises(ts.InputError, match="from the lowest to the highest"):
            ts.counts(
                events, "c", id="id", out_of=people, highest="c", levels={"c": wide}
            )
    both = ts.counts(
        events, "c", id="id", out_of=people, highest="c",
        levels={"c": WIDE | {"Down": "<=0"}},
    ).stats("n")  # fmt: skip
    assert [both.cell(name, "All") for name in ("Any", "Down")] == ["1", "0"]


def test_grades_below_zero_keep_the_order_that_was_written():
    events = pd.DataFrame({"id": [1, 1, 2, 2, 3], "g": [-3, 2, -1, 1, 0]})
    people = pd.DataFrame({"id": [1, 2, 3]})
    grades = {"0": 0, "1": [-1, 1], "2": [-2, 2], "3": [-3, 3]}
    for levels in (
        grades,
        {"Any": [*range(-3, 4)]} | grades,
        grades | {"2-3": [-3, -2, 2, 3]},
    ):
        table = ts.counts(
            events, "g", id="id", out_of=people, highest="g", levels={"g": levels}
        ).stats("n")
        want = {"0": "1", "1": "1", "2": "0", "3": "1", "Any": "3", "2-3": "1"}
        assert {k: table.cell(k, "All") for k in levels} == {k: want[k] for k in levels}


def test_a_line_with_nothing_below_it_does_not_disappear():
    """Who finished has no reason, so "Finished" has no lines below it."""
    ends = pd.DataFrame(
        {
            "id": range(10),
            "arm": ["A", "B"] * 5,
            "end": ["Finished"] * 5 + ["Stopped"] * 4 + ["Lost"],
            "why": [None] * 5 + ["Moved", "Moved", "Moved", "Died", None],
        }
    )
    of = {"columns": ["end", "why"], "id": "id", "by": "arm", "missing": False}

    def lines(**more):
        frame = ts.counts(ends, **of, **more).stats("n").frame
        return [
            tuple(x.strip() for x in row) for row in frame[["label", "A", "B"]].values
        ]

    by_hand = ends.groupby(["end", "arm"]).size()
    finished = ("Finished", *(str(by_hand["Finished", arm]) for arm in "AB"))
    assert finished == ("Finished", "3", "2")
    stopped = [("Stopped", "2", "2"), ("Moved", "1", "2")]
    assert lines(at_least=2) == [finished, *stopped]
    assert lines(at_least="40%") == [finished, *stopped]
    assert lines(at_least=3) == [finished]
    lost = ("Lost", "0", "1")
    assert lines(keep=lambda row: row.n["B"] > 0) == [finished, *stopped, lost]
    for rule in ({"at_least": 2}, {"keep": lambda row: row.n["B"] > 1}):
        assert lines(**rule, others="Other") == [
            finished, *stopped, ("Other", "1", "0"), ("Other", "0", "1"),
        ]  # fmt: skip


def test_a_rule_does_not_hide_a_line_below_which_nothing_is_known():
    ends = pd.DataFrame(
        {"id": range(4), "end": list("aabb"), "why": [None] * 3 + ["x"]}
    )
    table = ts.counts(
        ends, ["end", "why"], id="id", missing=False, keep=lambda row: row.n["All"] > 1
    )
    assert table.stats("n").frame["label"].tolist() == ["a"]


@pytest.mark.parametrize("sign", ["NE", "-", ""])
def test_a_mean_without_a_logarithm_has_one_note_for_its_sign(sign):
    df = pd.DataFrame(
        {"id": range(6), "arm": ["A"] * 3 + ["B"] * 3, "x": [0.0, 2, 3, 4, 5, 7]}
    )
    cells = {"rows": ["n", "sd", "geometric mean"], "no_value": sign}
    once = df.assign(t=1)
    for table in (
        ts.summary(df, "x", by="arm").stats(**cells),
        ts.over_time(once, "x", time="t", id="id", by="arm").stats(**cells),
        ts.summary(df, "x", by="arm").stats(**cells).compare("B"),
    ):
        assert sign in table.frame["A"].str.strip().tolist()
        assert (f"{sign} = not estimable." in table.notes) == (sign == "-")
        short = "Abbreviation: NE, not estimable."
        assert (table.notes[-1] == short) == (sign == "NE")
        assert "x: 1 value is 0; the logarithm is not defined." in table.notes


@pytest.mark.parametrize("what", ["none", "events"])
@pytest.mark.parametrize("highest", [None, "sev"])
def test_one_number_of_a_group_has_no_place_in_the_columns_of_its_levels(what, highest):
    """ "none" once printed the numbers of "any" there, and "events" nothing."""
    people, events = trial()
    of = {"id": "id", "by": "arm", "out_of": people, "highest": highest}
    levels = {"sev": ["LOW", "MEDIUM", "HIGH"]}
    with pytest.raises(ts.InputError, match=rf"'{what}'.*one number for a group"):
        ts.counts(
            events, ["t", "sev"], **of, levels=levels, across="levels",
            top_rows={"Any": "any", "Line": what},
        )  # fmt: skip
    table = ts.counts(
        events, ["t", "sev"], **of, levels=levels, across="levels",
        top_rows={"Any": "any"},
    )  # fmt: skip
    assert table.cell("Any", "B | LOW") == "1 (100)"


def test_a_line_whose_named_lines_are_all_empty_does_not_disappear():
    """The lines below "No" are named in levels=, but nobody is in them."""
    data = pd.DataFrame(
        {"id": range(5), "in": list("NNYYY"), "end": [None, None, "a", "a", "b"]}
    )
    of = {"id": "id", "missing": False, "levels": {"end": ["a", "b"]}}
    for rule in ({"at_least": 2}, {"keep": lambda row: row.n["All"] > 1}):
        for more in ({}, {"others": "Other"}):
            table = ts.counts(data, ["in", "end"], **of, **rule, **more).stats("n")
            found = [*zip(table.frame["label"], table.frame["All"], strict=True)]
            other = [("Other", "1")] if more else []
            assert [(a.strip(), b.strip()) for a, b in found] == [
                ("Y", "3"), ("a", "2"), *other, ("N", "2"),
            ]  # fmt: skip
