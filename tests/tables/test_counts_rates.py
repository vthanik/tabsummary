"""Rates and ``keep=`` in ``ts.counts``."""

from __future__ import annotations

import csv
import subprocess
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import pilot

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "who": [1, 2, 3, 4, 5],
        "arm": list("AAABB"),
        "sex": list("MFMMF"),
        "days": [100.0, 200.0, 300.0, 400.0, None],
    }
)
EVENTS = pd.DataFrame(
    {
        "who": [1, 1, 2, 4, 4, 5],
        "term": ["Ache", "Ache", "Rash", "Ache", "Rash", "Ache"],
        "grade": [1, 3, 2, 1, 2, 3],
        "day": [40.0, 10.0, None, 500.0, 0.0, 7.0],
    }
)
YEAR = 365.25


def rates(
    people: Any = PEOPLE, events: Any = EVENTS, what: Any = "term", **options: Any
) -> ts.Result:
    usual = {
        "time_at_risk": "days",
        "until": "day",
        "time_unit": "days",
        "sort": "alphabet",
    }
    subjects = ts.subject_data(people, id="who", by="arm")
    return subjects.counts(events, what, **(usual | options))


def values(result: ts.Result, statistic: str) -> dict[tuple[str, str], float]:
    return {
        (n["level"], n["group"]): n["value"]
        for n in result._board.numbers
        if n["statistic"] == statistic
    }


def labels(result: ts.Result) -> list[str]:
    return [row.label for row in result._board.rows]


@pytest.mark.parametrize("make", [pd.DataFrame, pl.from_pandas])
def test_a_rate_stops_the_time_at_the_first_event(make: Any) -> None:
    result = rates(make(PEOPLE), make(EVENTS)).stats("rate (ci)")
    years = values(result, "years of the rate")
    # Subject 1 has it on day 10, subject 4 after the end, subject 5 has no time
    assert years["Ache", "A"] == pytest.approx((10 + 200 + 300) / YEAR)
    assert years["Ache", "B"] == pytest.approx(400 / YEAR)
    # Subject 2 without a day counts with the whole time, subject 4 on day 0 with none
    assert years["Rash", "A"] == pytest.approx(600 / YEAR)
    assert years["Rash", "B"] == 0
    assert values(result, "rate")["Ache", "A"] == pytest.approx(100 * YEAR / 510)
    assert result.notes[1:] == (
        "Rate = subjects with the event per 100 subject-years at risk. Time at risk "
        "ends at the first event.",
        "1 year = 365.25 days.",
        "95% CI for rates: exact Poisson.",
        "Excluded from the rates: 1 subject with missing days.",
        "1 event after the end of days: included, with the full time at risk.",
        "1 event with missing day: included, with the full time at risk.",
        "1 event with day = 0: included, with no time at risk.",
        "NE = not estimable.",
    )


def test_all_events_for_all_the_time() -> None:
    result = rates(until=None, per=1).stats("event rate")
    assert values(result, "event rate")["Ache", "A"] == pytest.approx(2 * YEAR / 600)
    assert values(result, "events of the event rate")["Ache", "B"] == 1
    assert (
        "Event rate = all events, including repeated events, per 1 "
        "subject-year at risk." in result.notes
    )
    assert not any("CI for rates" in note for note in result.notes)


def test_the_notes_name_the_time_as_the_table_does() -> None:
    people = ts.subject_data(
        PEOPLE, id="who", by="arm", labels={"days": "Time in the study"}
    )
    notes = people.counts(
        EVENTS, "term", time_at_risk="days", until="day", time_unit="days"
    ).stats("rate")
    assert (
        "Excluded from the rates: 1 subject with missing Time in the "
        "study." in notes.notes
    )


@pytest.mark.parametrize(
    ("unit", "year"), [("weeks", YEAR / 7), ("months", 12), ("years", 1)]
)
def test_the_time_can_count_other_units(unit: str, year: float) -> None:
    result = rates(until=None, time_unit=unit).stats("event rate")
    assert values(result, "years of the event rate")["Ache", "A"] == pytest.approx(
        600 / year
    )
    assert ("1 year = 365.25 days." in result.notes) == (unit == "weeks")


def test_only_those_who_can_have_it_give_time() -> None:
    result = rates(at_risk={"Ache": {"sex": "M"}}).stats("rate and at risk: {at risk}")
    assert values(result, "at risk")["Ache", "A"] == 2
    result = rates(at_risk={"Ache": {"sex": "M"}}).stats("rate")
    assert values(result, "years of the rate")["Ache", "A"] == pytest.approx(310 / YEAR)


def test_the_parts_of_the_worst_grade_have_their_own_rate() -> None:
    result = rates(what=["term", "grade"], highest="grade").stats("rate")
    assert labels(result) == ["Ache", "1", "2", "3", "Rash", "1", "2", "3"]
    parts = {
        (n["level"], n["group"], n["statistic"].split()[0]): n["value"]
        for n in result._board.numbers
        if n["column"] == "grade" and n["within"].endswith("Ache")
    }
    # Subject 1 had grade 3, the highest, on day 10
    assert parts["3", "A", "events"] == 1
    assert parts["3", "A", "years"] == pytest.approx(510 / YEAR)
    assert parts["1", "A", "events"] == 0
    assert parts["1", "A", "years"] == pytest.approx(600 / YEAR)


def test_a_rate_compares_as_a_rate() -> None:
    people = PEOPLE.assign(days=[100, 200, 300, 400, 500])
    result = rates(people, until=None, per=10).stats("event rate")
    ratio = result.compare("B", "rate ratio")
    a, b = 2 / 600, 2 / 900
    assert values(ratio, "rate ratio")["Ache", "A"] == pytest.approx(a / b)
    difference = result.compare("B", "rate difference")
    found = values(difference, "rate difference")["Ache", "A"]
    assert found == pytest.approx(10 * YEAR * (a - b))


def test_statistics_beside_each_other_compare_their_rate() -> None:
    people = PEOPLE.assign(days=[100, 200, 300, 400, 500])
    result = rates(people, until=None, across="stats").stats(["n", "event rate"])
    ratio = values(result.compare("B", "rate ratio"), "rate ratio")
    assert ratio["Ache", "A"] == pytest.approx((2 / 600) / (2 / 900))


def test_who_has_no_event_has_no_rate() -> None:
    result = rates(top_rows={"None": "none"}).stats("rate (ci)")
    assert result.cell("None", "A") == "1"
    result = rates(top_rows={"None": "none"}).stats(["n", "rate (ci)"])
    assert labels(result)[:2] == ["None", "Ache"]


def test_a_rate_below_the_count_compares_too() -> None:
    people = PEOPLE.assign(days=[100, 200, 300, 400, 500])
    result = rates(people, until=None).stats(["n", "event rate"])
    assert labels(result)[:2] == ["Ache", "Event rate"]
    ratio = result.compare("B", "rate ratio")
    assert values(ratio, "rate ratio")["Ache", "A"] == pytest.approx(1.5)


@pytest.mark.parametrize(
    ("options", "words", "say"),
    [
        ({"time_at_risk": None, "until": None}, "rate", 'time_at_risk="days_followed"'),
        ({"until": None}, "rate", 'until="day"'),
        ({"time_at_risk": None}, "n", "until= needs the time"),
        ({"time_unit": None}, "rate", 'time_unit="days"'),
        ({"time_unit": "day"}, "rate", "days"),
        ({"per": 0}, "rate", "per= is a number of years above 0"),
        ({"per": True}, "rate", "per= is a number of years above 0"),
        ({"time_at_risk": "dayz"}, "rate", "Did you mean 'days'"),
        ({"until": "dax"}, "rate", "Did you mean 'day'"),
    ],
)
def test_what_a_rate_needs(options: Any, words: str, say: str) -> None:
    with pytest.raises(ts.InputError, match=say):
        rates(**options).stats(words)


def test_an_event_before_the_start_stops_with_help() -> None:
    early = EVENTS.assign(day=[40, -3, 1, 1, 1, 1])
    with pytest.raises(ts.InputError, match=r"'day': \['>=0', None\]"):
        rates(events=early)
    assert rates(events=early, where={"day": ">=0"}).stats("rate")


def test_a_subject_in_two_groups_has_no_clear_time() -> None:
    both = pd.concat([PEOPLE, PEOPLE.head(1).assign(arm="B")])
    events = EVENTS.assign(arm=list("AAABBB"))
    with pytest.raises(ts.InputError, match="so the days is not clear"):
        ts.counts(
            events, "term", by="arm", id="who", out_of=both,
            time_at_risk="days", time_unit="days",
        )  # fmt: skip


def test_a_time_below_0_stops() -> None:
    with pytest.raises(ts.InputError, match="days holds a time below 0"):
        rates(PEOPLE.assign(days=[-1, 2, 3, 4, 5]))


def test_time_without_a_rate_in_a_cell_is_a_note() -> None:
    assert 'No cell shows a rate. Write .stats("rate (ci)").' in rates().notes


def test_no_events_at_all() -> None:
    result = rates(events=EVENTS.head(0)).stats("rate (ci)")
    assert labels(result) == ["No subjects with an event"]


def test_keep_takes_a_rule_for_a_row() -> None:
    def rule(row: Any) -> bool:
        return bool(row.percent["A"] >= 30 and row.n["B"] > 1)

    result = rates(time_at_risk=None, until=None, keep=rule)
    assert labels(result) == ["Ache"]
    assert "Not shown: Rash (1 row)." in result.notes


def test_keep_names_only_the_lines_that_the_rule_took_away() -> None:
    subjects = ts.subject_data(PEOPLE, id="who", by="arm")
    more = pd.concat([EVENTS, pd.DataFrame({"who": [1], "term": ["Rare"]})])
    rule = subjects.counts(
        more, "term", at_least="40%", keep=lambda r: "Rash" not in r.label
    )
    taken = [note for note in rule.notes if note.startswith("Not shown")]
    assert taken == ["Not shown: Rash (1 row)."]
    by_events = rates(
        time_at_risk=None, until=None, keep=lambda row: row.events["A"] == 1
    )
    assert labels(by_events) == ["Rash"]


def test_keep_and_at_least_work_together() -> None:
    both = rates(
        time_at_risk=None, until=None, at_least=2, keep=lambda row: row.label != "Ache"
    )
    assert "Ache" not in labels(both)
    assert "Rash" not in labels(both)


def test_keep_leaves_the_class_and_its_count() -> None:
    events = EVENTS.assign(group="All")
    subjects = ts.subject_data(PEOPLE, id="who", by="arm")
    result = subjects.counts(
        events, ["group", "term"], keep=lambda row: row.label == "Rash"
    ).stats("n")
    assert [(r.label, r.cells["A"]) for r in result._board.rows] == [
        ("All", "2"),
        ("Rash", "1"),
    ]


def test_keep_with_a_wrong_group_or_no_rule_stops_with_help() -> None:
    usual = {"time_at_risk": None, "until": None}
    with pytest.raises(ts.InputError, match="there is no group 'C'"):
        rates(keep=lambda row: row.n["C"] > 0, **usual)
    with pytest.raises(ts.InputError, match="write a rule for a row"):
        rates(keep="5%", **usual)


def test_a_block_without_a_line_left_has_no_heading() -> None:
    events = EVENTS.assign(kind=["x", "x", "y", "x", "y", "x"])
    subjects = ts.subject_data(PEOPLE, id="who", by="arm")
    result = subjects.counts(
        events, "term", within="kind", keep=lambda row: row.label == "Ache"
    )
    assert labels(result) == ["x", "Ache"]


def test_every_rate_of_the_pilot_study_agrees_with_r(tmp_path: Path) -> None:
    try:
        ready = subprocess.run(
            ["Rscript", "-e", "stopifnot(nchar(R.home()) > 0)"], capture_output=True
        )
    except FileNotFoundError:
        pytest.skip("R is not on this computer.")
    if ready.returncode:
        pytest.skip("R does not run.")
    adsl, adae = pilot("adsl"), pilot("adae")
    subjects = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
    result = subjects.counts(
        adae, "AEBODSYS", where={"TRTEMFL": "Y"}, time_at_risk="TRTDUR", until="ASTDY",
        time_unit="days",
    ).stats(["rate (ci)", "event rate (ci)"])  # fmt: skip
    safe = adsl[adsl["SAFFL"] == "Y"]
    events = adae[adae["TRTEMFL"] == "Y"]
    safe[["USUBJID", "TRT01A", "TRTDUR"]].to_csv(tmp_path / "sl.csv", index=False)
    events[["USUBJID", "AEBODSYS", "ASTDY"]].to_csv(tmp_path / "ae.csv", index=False)
    (tmp_path / "rates.R").write_text(IN_R)
    subprocess.run(["Rscript", "rates.R"], cwd=tmp_path, check=True)
    names = ("rate", "rate ci low", "rate ci high")
    ours = {n: values(result, n) for one in names for n in (one, f"event {one}")}
    with (tmp_path / "out.csv").open() as file:
        theirs = list(csv.DictReader(file))
    assert len(theirs) == sum(map(len, ours.values())) > 400
    for row in theirs:
        found = ours[row["what"]][row["level"], row["arm"]]
        assert found == pytest.approx(float(row["value"]), rel=1e-9), row


IN_R = """
sl <- read.csv("sl.csv"); ae <- read.csv("ae.csv"); out <- NULL
for (level in unique(ae$AEBODSYS)) for (arm in unique(sl$TRT01A)) {
  p <- sl[sl$TRT01A == arm, ]
  e <- ae[ae$AEBODSYS == level & ae$USUBJID %in% p$USUBJID, ]
  first <- vapply(p$USUBJID, function(u) min(e$ASTDY[e$USUBJID == u], Inf,
    na.rm = TRUE), 0)
  a <- poisson.test(length(unique(e$USUBJID)), sum(pmin(p$TRTDUR, first)) / 365.25)
  b <- poisson.test(nrow(e), sum(p$TRTDUR) / 365.25)
  what <- c("rate", "rate ci low", "rate ci high")
  out <- rbind(out, data.frame(level, arm, what = c(what, paste("event", what)),
    value = 100 * c(a$estimate, a$conf.int, b$estimate, b$conf.int)))
}
write.csv(out, "out.csv", row.names = FALSE)
"""


def test_a_test_of_rates_does_not_forget_the_strata() -> None:
    table = rates(until=None).stats("event rate").compare()
    with pytest.raises(ts.InputError, match="rates cannot be adjusted here"):
        _ = table.p_values(strata="sex").tables


# ---- "years"


def test_years_are_the_time_behind_the_rate_of_the_table() -> None:
    first, whole = (10 + 200 + 300) / YEAR, 600 / YEAR  # of Ache in A
    for stats, wanted in (
        ("rate, years", first),
        (["n (%)", "years", "rate"], first),
        (["n", "years", "event rate (ci)"], whole),
        ("years", first),  # until= is written
        ("{event rate:.1f} in {years} years", whole),
    ):
        for across in (None, "stats"):
            found = values(rates(across=across).stats(stats), "years")
            assert found["Ache", "A"] == pytest.approx(wanted), stats
    assert values(rates(until=None).stats("years"), "years")["Ache", "A"] == whole
    both = rates().stats(categories=["at risk", "years"])
    assert [both.cell(r, "A") for r in ("Ache", "Ache > Years")] == ["3", "1.4"]
    # 100 years or 1 year of the rate do not change the years
    table = rates(per=1).stats(["rate", "years"])
    assert [table.cell(r, "A") for r in ("Ache", "Ache > Years")] == ["0.72", "1.4"]
    assert table.precision(years=".3f").cell("Ache > Years", "A") == "1.396"


def test_years_of_two_rates_stand_in_the_cell_of_their_rate() -> None:
    both = ["{rate:.2f} ({years:.1f})", "All: {event rate:.2f} ({years:.1f})"]
    table = rates(per=1).stats(both)
    assert table.cell("Ache", "A") == "0.72 (1.4)"
    assert table.cell("Ache > All", "A") == "1.22 (1.6)"
    for unclear in (["rate", "event rate", "years"], "rate, event rate, years"):
        with pytest.raises(ts.InputError, match=r"years.*in the cell of its rate"):
            rates().stats(unclear)


def test_years_need_a_time_and_say_which_one() -> None:
    with pytest.raises(ts.InputError, match="'years' needs the time of each subject"):
        rates(time_at_risk=None, until=None).stats(["n", "years"])
    until = "Years = total time at risk of all subjects. Time at risk ends at the first"
    notes = rates().stats(["n", "years"]).notes
    assert f"{until} event." in notes
    assert any("with missing day" in n for n in notes)
    notes = rates(until=None).stats(["n", "years"]).notes
    assert "Years = total time at risk of all subjects." in notes
    assert not any("rate" in n and "Excluded" not in n for n in notes)
    assert "Years" not in "".join(rates().stats("rate").notes)


def test_years_beside_a_rate_do_not_change_what_is_compared() -> None:
    people = PEOPLE.assign(days=[100, 200, 300, 400, 500])
    for more in ("years", "at risk"):
        table = rates(people, until=None, across="stats").stats(
            ["n", more, "event rate"]
        )
        ratio = values(table.compare("B", "rate ratio"), "rate ratio")
        assert ratio["Ache", "A"] == pytest.approx((2 / 600) / (2 / 900)), more


def test_years_of_parts_and_top_rows() -> None:
    table = rates(
        what="grade", highest="grade",
        top_rows={"Any": "any", "None": "none", "Events": "events"},
    ).stats(["n", "years"])  # fmt: skip
    found = values(table, "years")
    assert found["3", "A"] == pytest.approx(510 / YEAR)
    assert found["1", "A"] == pytest.approx(600 / YEAR)
    assert table.cell("Any > Years", "A") == "1.4"
    assert table.cell("None", "A") == "1"
