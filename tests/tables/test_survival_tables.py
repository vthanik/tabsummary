"""``ts.survival`` against R (package survival) and hand-made cases."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import pilot
from reference import LUNG, SEX, check, expected, line, same, text

import tabular_summary as ts


def lung(data: Any = LUNG, **options: Any) -> ts.Result:
    said = {"time": "time", "event": {"event": 1}, "by": "sex", "levels": SEX}
    return ts.survival(data, **(said | options))


@pytest.mark.parametrize("engine", ["pandas", "polars"])
@pytest.mark.parametrize("group", ["Men", "Women"])
def test_all_rows_are_those_of_r(engine: str, group: str) -> None:
    data = LUNG if engine == "pandas" else pl.from_pandas(LUNG)
    table = lung(data, at=[180, 365]).stats(
        ["events (%)", "median (ci)", "q1 (ci)", "q3 (ci)", "event-free (ci)",
         "at risk", "mean time to 365"]
    )  # fmt: skip
    found = table.numbers
    if engine == "polars":
        found = pd.DataFrame(found.to_dict(as_series=False))
    for name, value in expected("tables", f"survival {group}").items():
        where = {"group": group, "statistic": name}
        if name.endswith((" 180", " 365")):
            where["statistic"], where["level"] = name.rsplit(" ", 1)
        same(line(found, **where)["value"], value, name)


def test_the_table_as_it_prints() -> None:
    table = lung(time={"time": "Survival"}, at=[180], time_unit="days")
    assert text(table) == [
        ["Events, n (%)", "111 (81.0)", "53 (58.9)"],
        ["Censored, n (%)", "26 (19.0)", "37 (41.1)"],
        ["Survival, days", "", ""],
        ["  Median (95% CI)", "270 (212, 310)", "426 (345, 524)"],
        ["  Q1, Q3", "147, 457", "226, 687"],
        ["Event-free, % (95% CI)", "", ""],
        ["  At 180 days", "64.9 (56.3, 72.3)", "84.2 (74.8, 90.4)"],
    ]
    assert table.notes[:-1] == (
        "Kaplan-Meier estimates with 95% CI (log-log method).",
    )


def test_the_curve_can_be_drawn_from_the_table() -> None:
    result = lung(at=[0, 180, 365])
    curve = result.tables["curve"]
    men = curve[curve["group"] == "Men"]
    assert men["events"].sum() == 111
    assert men["censored"].sum() == 26
    assert men["at_risk"].iloc[0] == 137
    assert {"estimate", "conf_low", "conf_high", "std_error"} <= {*curve.columns}
    risk = result.tables["event-free"]
    assert risk[risk["group"] == "Men"]["at_risk"].tolist() == [137, 89, 35]


def test_a_plus_marks_who_is_still_without_the_event() -> None:
    table = lung().stats("range")
    assert table.cell("Range", "Men") == "11, 1022+"
    assert "+ = censored observation." in table.notes


def test_other_units() -> None:
    table = lung(at="every 12", time_unit="days", show_in="months")
    labels = [row[0].strip() for row in text(table)]
    assert labels[-2:] == ["At 12 months", "At 24 months"]
    assert table.cell("Median (95% CI)", "Men") == "8.87 (6.97, 10.18)"
    assert "1 month = 30.4375 days." in table.notes


SMALL = pd.DataFrame(
    {"g": list("AAABBB"), "t": [1, 2, 3, 1, 2, 2], "e": [0, 0, 0, 1, 1, 1]}
)


def small(data: pd.DataFrame = SMALL, **options: Any) -> ts.Result:
    return ts.survival(data, time="t", event={"e": 1}, by="g", **options)


def test_nobody_and_everybody_has_the_event() -> None:
    assert "NE, not estimable" in small().notes[-1]
    table = small(at=[1]).compare("A").p_values()
    assert table.cell("Events, n (%)", "A") == "0"
    assert table.cell("Events, n (%)", "B") == "3 (100)"
    assert table.cell("Median (95% CI)", "A") == "NE"
    assert table.cell("At 1", "A") == "100.0 (NE)"
    assert table.cell("Hazard ratio (95% CI)", "B") == "NE"
    assert "NE, not estimable" in table.notes[-1]


def test_one_subject_and_an_empty_group() -> None:
    one = ts.survival(SMALL.iloc[3:4], time="t", event={"e": 1}, at=[1])
    assert one.cell("Events, n (%)") == "1 (100)"
    empty = small(levels={"g": ["A", "B", "C"]}).compare("A").p_values()
    assert empty.cell("Events, n (%)", "C") == "0"
    assert empty.cell("p-value", "C") == "NE"


def test_rows_without_a_time_are_counted() -> None:
    data = SMALL.assign(t=[1, 2, None, 1, 2, 2])
    table = small(data)
    assert table.cell("Censored, n (%)", "A") == "2 (100)"
    assert "Excluded: 1 row with missing time or event status." in table.notes


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"event": "e"}, "event=: write the column and the value"),
        ({"event": {"e": {"x": 1}}}, "one kind of event at a time"),
        ({"time": "u"}, "there is no column 'u'"),
        ({"time": None}, "name the column with the time"),
        ({"time": ["t", "e"]}, "time=: name one column"),
        ({"at": "each 3"}, "is not clear"),
        ({"at": [-1]}, "Times start at 0"),
        ({"show_in": "months"}, "needs the unit of the data"),
        ({"method": "loglog"}, "log-log"),
    ],
)
def test_mistakes(options: dict[str, Any], message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        ts.survival(SMALL, **({"time": "t", "event": {"e": 1}} | options))


def test_negative_times_and_cells_that_do_not_fit() -> None:
    with pytest.raises(ts.InputError, match=r"negative in 1 row \(-1\)"):
        small(SMALL.assign(t=[-1, 2, 3, 1, 2, 2]))
    with pytest.raises(ts.InputError, match="does not fit a time to an event"):
        small().stats("mean (sd)")
    with pytest.raises(ts.InputError, match="needs its end"):
        small().stats("mean time")
    with pytest.raises(ts.InputError, match="need times"):
        small().stats("at risk")


def test_the_steps_of_the_subjects_do_not_stop_a_survival_table() -> None:
    people = SMALL.assign(id=range(6))
    subjects = ts.subject_data(people, id="id", by="g").stats("mean (sd)")
    table = subjects.survival(people, time="t", event={"e": 1})
    assert table.cell("Events, n (%)", "B") == "3 (100)"
    with pytest.raises(ts.InputError, match="write the columns with their words"):
        subjects.survival("t")


def test_the_skin_events_of_the_pilot_study() -> None:
    """The picture that the owner approved: numbers calculated with R survival."""
    adtte = pilot("adtte")
    table = (
        ts.survival(
            adtte, time={"AVAL": "Time to event"}, event={"CNSR": 0}, by="TRTP",
            id="USUBJID", at=[30, 90, 180], time_unit="days",
            levels={"TRTP": {"P": "Placebo", "L": "Xanomeline Low Dose",
                             "H": "Xanomeline High Dose"}},
        )
        .compare("P")
        .p_values()
    )  # fmt: skip
    found = {row[0].strip(): row[1:] for row in text(table)}
    assert found["Events, n (%)"] == ["29 (33.7)", "62 (73.8)", "61 (72.6)"]
    assert found["Median (95% CI)"] == ["NE", "33 (27, 48)", "36 (23, 46)"]
    assert found["At 30 days"][2] == "53.0 (41.1, 63.6)"
    assert found["Hazard ratio (95% CI)"][1:] == [
        "4.08 (2.59, 6.42)",
        "4.92 (3.08, 7.85)",
    ]
    assert found["p-value"][1:] == ["<0.001", "<0.001"]


COMPARISONS = [
    ("hazard ratio", {}),
    ("hazard ratio breslow", {"ties": "breslow"}),
    ("hazard ratio strata", {"strata": "ecog"}),
    ("hazard ratio adjust", {"adjust": ["age", "ecog"]}),
    ("hazard ratio both", {"adjust": ["age"], "strata": ["ecog"]}),
    ("hazard ratio adjust breslow", {"adjust": ["age", "ecog"], "ties": "breslow"}),
]


@pytest.mark.parametrize(("test", "options"), COMPARISONS)
def test_hazard_ratios_are_those_of_r(test: str, options: dict[str, Any]) -> None:
    table = lung().compare("Men", **options).p_values()
    row = line(table.tables["comparisons"])
    check(row, "tables", test, "estimate", "conf_low", "conf_high", "p_value")


@pytest.mark.parametrize(
    ("test", "options"), [("log-rank", {}), ("log-rank strata", {"strata": "ecog"})]
)
def test_log_rank_is_that_of_r(test: str, options: dict[str, Any]) -> None:
    table = lung().compare("Men", **options).p_values()
    check(line(table.tables["tests"]), "tables", test, "p_value")
    before = lung().p_values(**options)
    check(line(before.tables["tests"]), "tables", test, "p_value")


def test_the_wald_test_takes_the_ties_of_the_hazard_ratio() -> None:
    base = ts.survival(LUNG, time="time", event={"event": 1}, by="sex", levels=SEX)
    table = base.compare("Men", ties="breslow").p_values("wald")
    want = expected("tables", "hazard ratio breslow")["p_value"]
    same(line(table.tables["tests"])["p_value"], want, "p")


@pytest.mark.parametrize("steps", ["compare", "p_values", "subgroups"])
def test_rows_without_a_stratum_are_told(steps: str) -> None:
    data = LUNG.assign(ecog=LUNG["ecog"].where(LUNG.index > 2))
    base = ts.survival(data, time="time", event={"event": 1}, by="sex", levels=SEX)
    if steps == "p_values":
        table = base.p_values(strata="ecog")
    else:
        table = base.compare("Men", strata="ecog")
    if steps == "subgroups":
        table = table.subgroups(["old"])
    told = [n for n in table._board.notes if "stratum" in n]
    assert told == ["Excluded from the comparison: 3 rows with a missing stratum."]


def test_follow_up_is_the_reverse_curve_of_r() -> None:
    table = lung().stats(["follow-up (ci)", "Seen for: follow-up"])
    for group in ("Men", "Women"):
        want = expected("tables", f"follow-up sex={group}")
        if group == "Men":
            # The curve ends at 0 on day 1022. R has no limit there, SAS that day
            # (LIFETEST manual, Figure 74.4; see validation/FINDINGS.md)
            want["ci high"] = (1022, 1e-7)
        for name, statistic in (
            ("median", "follow-up"),
            ("ci low", "follow-up ci low"),
            ("ci high", "follow-up ci high"),
        ):
            where = {"group": group, "statistic": statistic}
            found = table.numbers[table.numbers["statistic"] == statistic]
            same(line(found.drop_duplicates(["group"]), **where)["value"],
                 want[name], name)  # fmt: skip
    assert table.cell("Median follow-up (95% CI)", "Women") == "529 (376, 740)"
    assert table.cell("Seen for", "Women") == "529"
    assert table.notes[-2] == (
        "Follow-up: reverse Kaplan-Meier method (events and censoring exchanged)."
    )


def test_a_curve_for_each_part_of_the_data() -> None:
    table = lung(within="part").stats(["events", "median"])
    rows = text(table)
    assert [r[0] for r in rows[::4]] == ["a", "b", "c"]
    for i, part in enumerate("abc"):
        alone = text(lung(LUNG[LUNG["part"] == part]).stats(["events", "median"]))
        inside = rows[4 * i + 1 : 4 * i + 4]
        assert [[r[0][2:], *r[1:]] for r in inside] == alone


def test_all_parts_print_with_the_same_decimals() -> None:
    data = pd.DataFrame(
        {
            "months": [3, 4, 8, 9, 2, 5, 7],
            "died": 1,
            "part": [*"AAAABBB"],
        }
    )
    table = ts.survival(data, time="months", event={"died": 1}, within="part")
    table = table.stats("median")
    assert [r[1] for r in text(table)] == ["N = 4", "", "6.0", "N = 3", "", "5.0"]
    data.loc[2, "months"] = 5  # now 4.5, between two values
    table = ts.survival(data, time="months", event={"died": 1}, within="part")
    assert [r[1] for r in text(table.stats("median"))][2::3] == ["4.5", "5.0"]


def test_rows_that_repeat_the_subjects_are_told() -> None:
    who = [f"S-{i}" for i in range(len(LUNG))]
    twice = pd.concat(
        [LUNG.assign(who=who, what="death"), LUNG.assign(who=who, what="relapse")]
    )
    said = (
        "Each row of the data is counted as one subject, but who repeats for each "
        "what. "
    )
    said += "Write id='who', or choose one with where={'what': 'relapse'}."
    assert said in lung(twice).notes
    assert said in lung(twice, within="part").notes
    numbers = twice.assign(who=[*range(len(LUNG))] * 2)
    assert said in lung(numbers).notes
    quiet = [
        lung(twice, where={"what": "death"}),
        lung(twice, within="what"),
        lung(LUNG.assign(who=who)),
        lung(),
    ]
    assert not any("repeats" in note for t in quiet for note in t.notes)


def test_subjects_without_a_time_are_not_in_100_percent() -> None:
    data = LUNG.assign(who=range(len(LUNG)))
    people = ts.subject_data(data, id="who", by="sex", levels=SEX)
    data.loc[[0, 1, 6], "time"] = None
    table = people.survival(data, time="time", event={"event": 1})
    assert table.cell("Events, n (%)", "Men") == "109 (80.7)"  # of 135, not of 137
    assert table.notes[1:-1] == (
        "Excluded: 3 rows with missing time or event status.",
        "Percentages are based on subjects with a time. No time: 2 in Men, 1 in Women.",
    )


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"categories": "n (%)"}, "a time to an event has none"),
        ({"numbers": "events, median"}, "write events and median in two rows"),
        ({"numbers": "%"}, "'%' does not fit a time to an event"),
        ({"numbers": len}, "'len' does not fit a time to an event"),
    ],
)
def test_rows_that_a_time_cannot_have(said: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        lung().stats(said["numbers"]) if "numbers" in said else lung().stats(**said)


def test_rows_of_the_subjects_that_need_times() -> None:
    data = LUNG.assign(who=range(len(LUNG)))
    people = ts.subject_data(data, id="who", by="sex", levels=SEX).stats("at risk")
    table = people.survival(data, time="time", event={"event": 1})
    assert text(table) == [["time", "", ""]]
    table = people.survival(data, time="time", event={"event": 1}, at=[180])
    seen = LUNG[LUNG["time"] >= 180].groupby("sex").size()
    want = ["  At 180", str(seen[1]), str(seen[2])]
    assert text(table) == [["At risk", "", ""], want]


def test_an_interval_in_its_own_row_belongs_to_the_row_above() -> None:
    """``"event-free ci"`` once printed the interval of the median."""
    table = lung(at=[180, 365]).stats(["q1", "ci", "event-free", "event-free ci"])
    together = lung(at=[180, 365]).stats(["q1 (ci)", "event-free (ci)"])
    q1, *free = [r for r in text(together) if r[1]]
    limits = [cell[cell.index("(") :] for cell in q1[1:]]
    assert text(table)[1][0] == "  Q1"
    assert text(table)[2] == ["    95% CI", *limits]
    rows = text(table)[4:]
    assert [r[0] for r in rows] == ["  At 180", "    95% CI", "  At 365", "    95% CI"]
    for one, (number, interval) in zip(
        free, zip(rows[::2], rows[1::2], strict=True), strict=True
    ):
        both = zip(number[1:], interval[1:], strict=True)
        assert one[1:] == [f"{a} {b}" for a, b in both]


def test_an_interval_alone_names_its_statistic() -> None:
    rows = text(lung(at=[180]).stats(["event-free ci"]))
    assert rows == [["Event-free, % 95% CI", "", ""],
                    ["  At 180", "(56.3, 72.3)", "(74.8, 90.4)"]]  # fmt: skip


def test_a_quartile_of_plain_numbers_has_no_interval() -> None:
    """It once printed the interval of the mean behind the quartile."""
    with pytest.raises(ts.InputError, match=r"'q1' .* has no interval here"):
        str(ts.summary(LUNG, ["age"]).stats("q1 (ci)"))
