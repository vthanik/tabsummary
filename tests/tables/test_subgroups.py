"""``.subgroups()`` against R and hand-made cases."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import ADAS, ARMS, LUNG, SEX, VISITS, check, expected, line, same, text

import tabular_summary as ts

AGE = {"old": {"Under 65": False, "65 or older": True}}
SHARES = LUNG.assign(good=(LUNG["ecog"] <= 1).astype(int))


def survival(data: Any = LUNG) -> ts.Result:
    return ts.survival(
        data, time="time", event={"event": 1}, by="sex", levels=SEX | AGE
    ).compare("Men")


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_hazard_ratios_in_each_part(engine: str) -> None:
    data = LUNG if engine == "pandas" else pl.from_pandas(LUNG)
    result = survival(data).p_values().subgroups(["old"], interaction=True)
    found = result.tables["subgroups"]
    found = found if engine == "pandas" else found.to_pandas()
    names = ("estimate", "conf_low", "conf_high", "p_value")
    for level, old in (("Under 65", "FALSE"), ("65 or older", "TRUE")):
        row = line(found, level=level)
        check(row, "tables", f"subgroup old {old}", *names)
        want = expected("tables", f"subgroup old {old}")
        for key, group in (("group", "Women"), ("reference", "Men")):
            same(row[f"n_{key}"], want[f"n {group}"], group)
            same(row[f"events_{key}"], want[f"events {group}"], group)
    whole = line(found, label="All subjects")
    check(whole, "tables", "hazard ratio", *names)
    tests = [p for p in found["p_interaction"] if p == p and p is not None]
    same(tests[0], expected("tables", "interaction cox")["p_value"], "interaction")


def test_counts_of_the_groups_in_each_part() -> None:
    table = survival().subgroups(["old"])
    rows = {row[0].strip(): row for row in text(table)}
    assert rows["Under 65"][1:3] == ["55/70", "30/57"]
    assert rows["65 or older"][1:3] == ["56/67", "23/33"]


def test_interaction_of_shares_and_numbers() -> None:
    share = (
        ts.summary(SHARES, flags={"Good": {"good": 1}}, by="sex", levels=SEX | AGE)
        .compare("Men", "odds ratio (ci)")
        .subgroups(["old"], interaction=True)
    )
    number = (
        ts.summary(LUNG, "time", by="sex", levels=SEX | AGE)
        .stats("mean (sd)")
        .compare("Men")
        .subgroups(["old"], interaction=True)
    )
    for table, test in (
        (share, "interaction logistic"),
        (number, "interaction linear"),
    ):
        found = table.tables["subgroups"]["p_interaction"].dropna()
        same(found.iloc[0], expected("tables", test)["p_value"], test)


def test_a_part_without_events_does_not_stop_the_table() -> None:
    data = LUNG.assign(event=LUNG["event"].where(LUNG["old"], 0))
    table = survival(data).p_values().subgroups(["old"], interaction=True)
    rows = {row[0].strip(): row for row in text(table)}
    assert "NE" in rows["Under 65"]


def test_a_part_without_the_reference_group_does_not_stop_the_table() -> None:
    data = LUNG.assign(part=LUNG["old"].map({True: "many", False: "few"}))
    data.loc[data.index[data["sex"] == 2][:4], "part"] = "women"
    base = ts.summary(data, "time", by="sex", levels=SEX).stats("mean (sd)")
    table = base.compare("Men", adjust=["age"]).subgroups(["part"])
    rows = {row[0].strip(): row for row in text(table)}
    assert rows["women"][-1] == "NE"
    assert rows["many"][-1] != "NE"


@pytest.mark.parametrize(
    ("said", "message"),
    [
        (lambda: survival().subgroups(["old", "old"]), "name each column once"),
        (lambda: survival().subgroups(["age"]), "different values. Join them"),
        (lambda: survival().subgroups(["olds"]), "old"),
        (lambda: survival().subgroups(["old"]).p_values(), "is the last step"),
        (
            lambda: ts.summary(LUNG, "time", by="sex").subgroups(["old"]),
            r"belongs behind one .compare\(\)",
        ),
        (
            lambda: (
                ts.summary(LUNG, ["time", "age"], by="sex", levels=SEX)
                .stats("mean (sd)")
                .compare("Men")
                .subgroups(["old"])
            ),
            r"has 2 \(time, age\)\. Make",
        ),
        (lambda: survival().subgroups(["sex"]), "'sex' is the column of the groups"),
    ],
)
def test_mistakes(said: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        _ = said().tables


def test_a_slope_in_each_part_stays_in_the_model() -> None:
    base = ts.survival(
        LUNG, time="time", event={"event": 1}, by="sex", levels=SEX | AGE
    ).compare("Men", adjust=["old*age"])
    found = base.subgroups(["old"], interaction=True).tables["subgroups"]
    for level, old in (("Under 65", "FALSE"), ("65 or older", "TRUE")):
        row = line(found, level=level)
        names = ("estimate", "conf_low", "conf_high", "p_value")
        check(row, "tables", f"subgroup slope {old}", *names)
    test = found["p_interaction"].dropna().iloc[0]
    same(test, expected("tables", "interaction slope")["p_value"], "interaction")


def test_the_interaction_takes_the_same_ties() -> None:
    base = ts.survival(
        LUNG, time="time", event={"event": 1}, by="sex", levels=SEX | AGE
    ).compare("Men", ties="breslow")
    found = base.subgroups(["old"], interaction=True).tables["subgroups"]
    test = found["p_interaction"].dropna().iloc[0]
    same(test, expected("tables", "interaction breslow")["p_value"], "interaction")


def test_the_heading_says_which_event_the_table_is_about() -> None:
    people = ts.subject_data(
        LUNG.assign(who=range(len(LUNG))), id="who", by="sex", levels=SEX
    )
    data = LUNG.assign(who=range(len(LUNG)), what="Ache")
    for lines in ({"flags": {"Any event": {}}}, {"columns": "what"}):
        table = people.counts(data, **lines).compare("Men", groups=["Women"])
        heading = table.subgroups(["old"])._board.stub
        assert heading == ("Any event" if "flags" in lines else "Ache")


# ---- the model of the table, in each part

NUMBERS = ("estimate", "conf_low", "conf_high", "p_value")
HALVES = (("Under 65", "FALSE"), ("65 or older", "TRUE"))


def shares(data: Any = SHARES) -> ts.Result:
    flag = {"Good": {"good": 1}}
    return ts.summary(data, flags=flag, by="sex", levels=SEX | AGE)


def times(what: str, measure: Any = None, **more: Any) -> ts.Result:
    base = ts.summary(LUNG, "time", by="sex", levels=SEX | AGE).stats(what)
    return base.compare("Men", measure, **more)


def adas(data: Any, **more: Any) -> ts.Result:
    base = ts.summary(data, "change", by="arm", levels={"arm": ARMS})
    return base.stats("mean (sd)").compare("Placebo", **more)


def p_of(table: ts.Result, group: str = "Women") -> float:
    found = table.tables["subgroups"]
    return float(found[found["group"] == group]["p_interaction"].dropna().iloc[0])


def test_adjusted_effects_in_each_part() -> None:
    late = SHARES.assign(late=SHARES["time"] > 200)
    ratio = shares(late).compare("Men", "odds ratio (ci)", adjust=["late", "age"])
    for table, test in (
        (ratio, "subgroup odds ratio"),
        (times("mean (sd)", adjust=["age"]), "subgroup mean"),
    ):
        done = table.subgroups(["old"]).tables["subgroups"]
        for level, old in HALVES:
            check(line(done, level=level), "tables", f"{test} {old}", *NUMBERS)
    for table, test in (
        (ratio, "interaction logistic adjust"),
        (
            times("geometric mean", "mean ratio (ci)", adjust=["age"]),
            "interaction mean ratio",
        ),
    ):
        done = table.subgroups(["old"], interaction=True)
        same(p_of(done), expected("tables", test)["p_value"], test)


def test_strata_in_each_part() -> None:
    table = ts.survival(
        LUNG, time="time", event={"event": 1}, by="sex", levels=SEX | AGE
    ).compare("Men", strata=["ecog", "part"])
    done = table.p_values().subgroups(["old"])
    for level, old in HALVES:
        test = f"subgroup strata {old}"
        check(line(done.tables["subgroups"], level=level), "tables", test, *NUMBERS)
        p = line(done.tables["numbers"], level=level, statistic="p")["value"]
        same(p, expected("tables", test)["log-rank"], level)


@pytest.mark.parametrize("measure", ["difference", "ratio"])
def test_are_the_shares_further_apart_than_chance(measure: str) -> None:
    said = "difference (ci)" if measure == "difference" else "risk ratio (ci)"
    done = shares().compare("Men", said).subgroups(["part"], interaction=True)
    test = f"interaction risk {measure}"
    same(p_of(done), expected("tables", test)["p_value"], test)
    said = (
        "p for interaction: chi-square test of homogeneity, inverse-variance weights."
    )
    assert said in done._board.notes


def test_parts_that_say_nothing_about_equal_effects() -> None:
    # In part "a" nobody is good, so there is no ratio; "b" and "c" stay as they are
    none = SHARES.assign(good=SHARES["good"].where(SHARES["part"] != "a", 0))
    two = shares(none[none["part"] != "a"]).compare("Men", "risk ratio (ci)")
    three = shares(none).compare("Men", "risk ratio (ci)")
    p = p_of(two.subgroups(["part"], interaction=True))
    assert p_of(three.subgroups(["part"], interaction=True)) == p
    # A part without men, and one single part that is left
    men = none[(none["part"] != "b") | (none["sex"] == 2)]
    done = shares(men).compare("Men", "risk ratio (ci)")
    done = done.subgroups(["part"], interaction=True)
    assert text(done)[1] == ["part", "", "", "", "NE"]


def test_three_groups_have_a_test_for_each_pair() -> None:
    data = ADAS.assign(large=ADAS["site"].isin([701, 710]))
    done = adas(data, adjust="base").subgroups(["large"], interaction=True)
    heads = [(c.spanners, c.label) for c in done._board.columns][-2:]
    assert heads == [((), f"{g}\np for\ninteraction") for g in ("Low", "High")]
    for g in ("Low", "High"):
        row = line(done.tables["subgroups"], group=g, level="Yes")
        check(row, "tables", f"subgroup arms {g}", *NUMBERS)
        same(p_of(done, g), expected("tables", f"interaction arms {g}")["p_value"], g)
    assert (
        "p for interaction: F test, type 3, linear model, based on the two compared "
        "groups."
        in done._board.notes
    )


def test_subjects_without_a_value_are_in_no_part() -> None:
    data = LUNG.assign(old=LUNG["old"].astype(object))
    data.loc[[0, 1], "old"] = None
    done = survival(data).subgroups(["old"])
    found = done.tables["subgroups"]
    assert found["n_group"].sum() + found["n_reference"].sum() == 2 * len(LUNG) - 2
    assert "old: missing in 2 rows." in done._board.notes
    people = data.assign(who=range(len(data)))
    base = ts.subject_data(people, id="who", by="sex", levels=SEX | AGE)
    table = base.counts(people, flags={"Any event": {}}).compare("Men")
    assert "old: missing in 2 subjects." in table.subgroups(["old"])._board.notes


def test_only_the_line_that_is_compared() -> None:
    table = ts.summary(SHARES, ["ecog", "time"], by="sex", levels=SEX | AGE)
    table = table.stats("mean (sd)").compare("Men", of=["time"])
    alone = times("mean (sd)").subgroups(["old"]).tables["subgroups"]
    pd.testing.assert_frame_equal(table.subgroups(["old"]).tables["subgroups"], alone)
    # A risk ratio belongs to the yes or no, not to the mean above it
    flag = {"Good": {"good": 1}}
    both = ts.summary(SHARES, "time", flags=flag, by="sex", levels=SEX | AGE)
    both = both.stats("mean (sd)").compare("Men", "risk ratio (ci)")
    alone = shares().compare("Men", "risk ratio (ci)").subgroups(["old"])
    found = both.subgroups(["old"]).tables["subgroups"]
    pd.testing.assert_frame_equal(found, alone.tables["subgroups"])


@pytest.mark.parametrize(
    ("said", "message"),
    [
        (
            lambda: (
                ts.over_time(VISITS, "change", by="arm", time="visit", id="id")
                .compare("Placebo", method=ts.mmrm())
                .subgroups(["site"])
            ),
            r"not with ts.mmrm\(\)",
        ),
        (
            lambda: (
                shares()
                .compare("Men", "risk ratio (ci)", strata=["ecog"])
                .subgroups(["old"], interaction=True)
            ),
            r"with strata= write 'odds ratio \(ci\)' instead of 'risk ratio'",
        ),
        (
            lambda: (
                ts.summary(LUNG, "time", by="sex", levels=SEX | AGE)
                .stats("median")
                .compare("Men", "median difference (ci)")
                .subgroups(["old"], interaction=True)
            ),
            "does not know 'median difference'",
        ),
    ],
)
def test_more_mistakes(said: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        _ = said().tables


def test_an_interaction_that_no_model_can_estimate() -> None:
    # Women have one age here, so nothing separates sex from sex*old
    data = LUNG[(LUNG["sex"] == 1) | ~LUNG["old"]]
    base = ts.summary(data, "time", by="sex", levels=SEX | AGE).stats("mean (sd)")
    done = base.compare("Men").p_values().subgroups(["old"], interaction=True)
    rows = {row[0].strip(): row for row in text(done)}
    assert rows["old"][-1] == "NE"
    assert rows["65 or older"][3:5] == ["NE", "NE"]


def test_a_default_with_adjust_is_an_odds_ratio() -> None:
    done = shares().compare("Men", adjust="age").subgroups(["old"], interaction=True)
    said = shares().compare("Men", "odds ratio (ci)", adjust="age")
    said = said.subgroups(["old"], interaction=True)
    assert p_of(done) == p_of(said)
    assert set(done.tables["subgroups"]["measure"]) == {"odds ratio"}


def test_a_part_that_the_test_cannot_use() -> None:
    data = LUNG.assign(part=LUNG["old"].map({True: "many", False: "few"}))
    data.loc[data.index[data["sex"] == 2][:4], "part"] = "women"
    base = ts.summary(data, "time", by="sex", levels=SEX).stats("mean (sd)")
    done = base.compare("Men", adjust=["age"]).p_values().subgroups(["part"])
    rows = {row[0].strip(): row for row in text(done)}
    assert rows["women"][1:] == ["0", "4", "NE", "NE"]
    assert "NE = not estimable." in done._board.notes


def test_a_model_without_a_complete_row_in_one_part() -> None:
    data = LUNG.assign(age=LUNG["age"].where(LUNG["old"]))
    base = ts.summary(data, "time", by="sex", levels=SEX | AGE).stats("mean (sd)")
    base = base.compare("Men", adjust="age").p_values()
    done = base.subgroups(["old"], interaction=True)
    rows = {row[0].strip(): row for row in text(done)}
    assert rows["Under 65"][3:5] == ["NE", "NE"]
    assert rows["65 or older"][3:5] == rows["All subjects"][3:5]
    assert rows["old"][-1] == "NE"
    row = line(done.tables["subgroups"], level="65 or older")
    check(row, "tables", "subgroup mean TRUE", *NUMBERS)


def test_an_arm_without_a_complete_row() -> None:
    data = ADAS.assign(large=ADAS["site"].isin([701, 710]))
    data["base"] = data["base"].where(data["arm"] != "Low")
    done = adas(data, adjust="base").subgroups(["large"], interaction=True)
    assert text(done)[1][-2] == "NE"
    same(p_of(done, "High"), expected("tables", "interaction arms High")["p_value"], "")
