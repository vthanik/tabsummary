"""``ts.over_time``, also against the printed report of the CDISC pilot study."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import ARMS, pilot

import tabsummary as ts

LAB = pd.DataFrame(
    {
        "who": [1, 1, 2, 2, 3, 3, 4],
        "arm": list("AAAABBB"),
        "week": [0, 4, 0, 4, 0, 4, 0],
        "x": [5.1, 7.0, 6.2, 9.0, 5.5, None, 6.0],
        "c": ["CR", "PR", "PR", None, "CR", "CR", "PR"],
        "tp": ["pre"] * 7,
    }
)


def over(data: Any = LAB, columns: Any = "x", **options: Any) -> ts.Result:
    return ts.over_time(
        data, columns, **({"time": "week", "id": "who", "by": "arm"} | options)
    )


def rows(result: ts.Result) -> list[tuple[int, str, list[str]]]:
    board = result._board
    return [
        (r.indent, r.label, [r.cells.get(c.key, "") for c in board.columns])
        for r in board.rows
    ]


def twice(**more: Any) -> pd.DataFrame:
    return pd.concat([LAB, LAB.assign(tp="post", x=LAB.x + 1, **more)])


# ---- layouts


def test_statistics_below_each_visit() -> None:
    assert rows(over().stats(["n", "mean (sd)"])) == [
        (0, "0", ["", ""]),
        (1, "n", ["2", "2"]),
        (1, "Mean (SD)", ["5.65 (0.778)", "5.75 (0.354)"]),
        (0, "4", ["", ""]),
        (1, "n", ["2", "0"]),
        (1, "Mean (SD)", ["8.00 (1.414)", "NE"]),
    ]


def test_one_statistic_gives_one_row_for_each_visit() -> None:
    result = over().stats("n")
    assert rows(result) == [(0, "0", ["2", "2"]), (0, "4", ["2", "0"])]
    assert result._board.stub == "x, n\n  week"


def test_statistics_as_columns() -> None:
    result = over(across="stats").stats(["n", "mean"])
    assert rows(result) == [
        (0, "0", ["2", "5.65", "2", "5.75"]),
        (0, "4", ["2", "8.00", "0", "NE"]),
    ]


def test_value_and_change_below_and_beside_each_other() -> None:
    lab = LAB.assign(d=[None, 1.9, None, 2.8, None, None, None])
    below = over(lab, {"x": "Value", "d": "Change"}).stats("mean")
    assert rows(below) == [
        (0, "0", ["", ""]),
        (1, "Value, mean", ["5.65", "5.75"]),
        (0, "4", ["", ""]),
        (1, "Value, mean", ["8.00", "NE"]),
        (1, "Change, mean", ["2.35", "NE"]),
    ]
    beside = over(lab, {"x": "Value", "d": "Change"}, across="values").stats("mean")
    assert [c.label for c in beside._board.columns] == ["Value", "Change"] * 2
    assert rows(beside) == [
        (0, "0", ["5.65", "", "5.75", ""]),
        (0, "4", ["8.00", "2.35", "NE", "NE"]),
    ]


def test_text_gives_the_share_of_those_with_a_value() -> None:
    assert rows(over(columns="c")) == [
        (0, "0", ["", ""]),
        (1, "CR", ["1 (50.0)", "1 (50.0)"]),
        (1, "PR", ["1 (50.0)", "1 (50.0)"]),
        (0, "4", ["", ""]),
        (1, "CR", ["0", "1 (100)"]),
        (1, "PR", ["1 (100)", "0"]),
        (1, "Missing", ["1", "1"]),
    ]


def test_percent_of_the_group() -> None:
    got = rows(over(columns="c", percent_of="group", missing=False))
    assert got[-2:] == [(1, "CR", ["0", "1 (50.0)"]), (1, "PR", ["1 (50.0)", "0"])]


def test_values_of_a_text_column_beside_each_other() -> None:
    assert rows(over(columns="c", across="levels")) == [
        (0, "0", ["1 (50.0)"] * 4),
        (0, "4", ["0", "1 (100)", "1 (100)", "0"]),
    ]


def test_time_points_inside_a_visit() -> None:
    result = over(twice(), time=["week", "tp"], levels={"tp": ["pre", "post"]})
    assert rows(result.stats("mean"))[:3] == [
        (0, "0", ["", ""]),
        (1, "pre", ["5.65", "5.75"]),
        (1, "post", ["6.65", "6.75"]),
    ]


# ---- which visits


@pytest.mark.parametrize(
    ("at", "want"),
    [("every 4", ["4"]), ("0 to 8 by 4", ["0", "4"]), ([0, 3], ["0"])],
)
def test_only_some_times(at: Any, want: list[str]) -> None:
    assert [label for _, label, _ in rows(over(at=at).stats("n"))] == want


def test_a_time_without_values_is_told() -> None:
    assert "No values at 3." in over(at=[0, 3]).notes


def test_a_named_visit_prints_although_nobody_has_it() -> None:
    got = rows(over(levels={"week": [0, 4, 8]}).stats("n"))
    assert got[-1] == (0, "8", ["0", "0"])


def test_visits_stand_in_the_order_of_the_number_column() -> None:
    lab = LAB.assign(visit=LAB.week.map({0: "Start", 4: "After"}), visitN=LAB.week)
    got = rows(over(lab, time="visit").stats("n"))
    assert [label for _, label, _ in got] == ["Start", "After"]


# ---- one row for each subject


def test_two_rows_at_a_visit_stop_and_the_right_column_is_named() -> None:
    with pytest.raises(ts.InputError) as error:
        over(twice()).cell("0")
    text = str(error.value)
    assert "subject '1' has 2 values at 0" in text
    assert "time=['week', 'tp']" in text


def test_of_a_code_and_its_long_name_the_code_is_named() -> None:
    lab = twice().assign(a_long_name=lambda d: "Measured " + d.tp)
    with pytest.raises(ts.InputError, match="time=\\['week', 'tp'\\]"):
        over(lab).cell("0")


def test_two_equal_rows_stop_too() -> None:
    with pytest.raises(ts.InputError, match="No single column tells them apart"):
        over(pd.concat([LAB, LAB])).cell("0")


def test_an_empty_row_beside_a_value_is_no_second_value() -> None:
    lab = pd.concat([LAB, LAB]).reset_index(drop=True)
    lab.loc[7:, "x"] = None
    assert over(lab).stats("n").cell("0", "A") == "2"


def test_subjects_that_change_the_group() -> None:
    cross = pd.DataFrame(
        {
            "who": [1, 1, 1, 1, 2, 2, 2, 2, 3, 3],
            "arm": list("AABBBBAAAA"),
            "week": [0, 1] * 5,
            "x": [1, 2, 3, 4, 2, 3, 1, 5, 2, 2],
        }
    )
    got = rows(over(cross).stats(["n", "mean"]))
    assert got[1:3] == [(1, "n", ["3", "2"]), (1, "Mean", ["1.3", "2.5"])]
    with pytest.raises(ts.InputError, match="subjects change the group"):
        over(cross, total=True).cell("0")


# ---- odd data


def test_no_rows_at_all() -> None:
    result = over(LAB.iloc[:0], levels={"arm": ["A", "B"]})
    assert rows(result) == [(0, "No values", ["", ""])]


def test_one_subject() -> None:
    assert rows(over(LAB.iloc[:1]).stats("mean (sd)")) == [(0, "0", ["5.10 (NE)"])]


def test_other_names_and_polars_give_the_same_table() -> None:
    other = LAB.rename(
        columns={"who": "a", "arm": "b", "week": "c", "x": "d", "c": "e"}
    )
    result = ts.over_time(pl.from_pandas(other), "d", time="c", id="a", by="b")
    assert rows(result) == rows(over())


@pytest.mark.parametrize(
    ("options", "text"),
    [
        ({"time": "weeks"}, "Did you mean 'week'"),
        ({"across": "statistics"}, "across= must be one of"),
        ({"at": [3, 5]}, "week holds 0, 4"),
        ({"id": None}, "name the column with the subject"),
        ({"across": "levels"}, "x holds numbers"),
        ({"columns": "c", "across": "values"}, "c is text"),
        ({"within": "week"}, "in time= and in within="),
    ],
)
def test_wrong_calls_say_what_to_write(options: Any, text: str) -> None:
    with pytest.raises(ts.InputError, match=re.escape(text)):
        over(**options).cell("0")


# ---- the next steps


def test_the_notes_say_who_is_counted() -> None:
    lab = LAB.assign(week=[0, 4, 0, 4, 0, None, 8])
    result = over(lab, ["x", "c"], levels={"week": [0, 4], "c": ["CR"]})
    assert result.notes[:-1] == (
        "Percentages are based on subjects with a non-missing value at that visit.",
        "Excluded: 1 subject with missing week.",
        "Not shown: 2 subjects with another value of c (PR).",
    )
    assert over(percent_of="group", columns="c").notes == (
        "Percentages are based on all subjects in the group.",
    )
    assert over(columns="c").stats(categories="n").notes == ()
    assert over(columns="c").stats(categories="n (ci)").notes == (
        "Percentages are based on subjects with a non-missing value at that visit.",
        "95% CI for percentages: Wilson.",
    )


def test_numbers_and_text_together() -> None:
    result = over(columns=["x", "c"], at=0).stats("mean", categories="n")
    assert rows(result) == [
        (0, "0", ["", ""]),
        (1, "x, mean", ["5.65", "5.75"]),
        (1, "c, n", ["", ""]),
        (2, "CR", ["1", "1"]),
        (2, "PR", ["1", "1"]),
    ]
    beside = over(columns=["x", "c"], at=0, across="stats").stats("n")
    assert [r[:2] for r in rows(beside)] == [
        (0, "0"), (1, "x"), (1, "c"), (2, "CR"), (2, "PR"),
    ]  # fmt: skip


def test_compare_and_p_values() -> None:
    lab = LAB.assign(x=[5.0, 7, 6, 9, 5, 6, 8])
    result = over(lab).stats("mean").compare("A", "difference (ci)").p_values()
    difference, p = result._board.columns[-2:]
    # R: t.test(c(5, 8), c(5, 6))
    assert result._board.rows[0].cells[difference.key] == "1.0 (-12.3, 14.3)"
    assert result._board.rows[0].cells[p.key] == "0.625"
    assert p.role == "p"


START = pd.DataFrame(
    {
        "who": [*range(12)] * 2,
        "arm": [*"AAAABBBBCCCC"] * 2,
        "week": [0] * 12 + [4] * 12,
        "base": [5.0, 7, 6, 9, 5, 6, 8, 4, 3, 7, 8, 5] * 2,
        "d": [None] * 12 + [1.0, 3, 2, 4, 0, 1, 3, 2, 5, 6, 4, 7],
    }
)


@pytest.mark.parametrize("place", ["beside", "below"])
def test_an_adjusted_comparison_at_a_visit_without_values(place: str) -> None:
    alone = over(START, "d", at=4).stats("mean")
    both = over(START, "d").stats("mean")
    how: dict[str, Any] = {"to": "A", "adjust": ["base"], "place": place}
    alone, both = alone.compare(**how).p_values(), both.compare(**how).p_values()
    assert [t for r in rows(both)[1:2] for t in r[2] if t != "NE"] == []
    assert rows(both)[-(len(rows(alone)) - 1) :] == rows(alone)[1:]
    assert "NE, not estimable" in both.notes[-1]
    assert not any("no model" in note or ":  for" in note for note in both.notes)


def test_a_visit_that_no_model_can_use_adds_no_empty_note() -> None:
    late = START.iloc[12:].assign(week=8, d=[2.0, 5, 1, 6, 1, 3, 2, 4, 4, 9, 5, 6])
    table = over(pd.concat([START, late]), "d").stats("mean")
    table = table.compare("A", adjust=["base"], method=ts.mmrm()).p_values()
    assert "Excluded from the model (all values are equal): 0." in table.notes
    assert not any("no model" in note or ":  for" in note for note in table.notes)


@pytest.mark.parametrize(("gone", "ne"), [("A", 2), ("B", 1)])
def test_an_adjusted_comparison_when_a_group_has_no_values(gone: str, ne: int) -> None:
    data = START.assign(d=START.d.mask(START.arm == gone))
    table = over(data, "d", at=4).stats("mean").compare("A", adjust=["base"])
    board = table._board
    effects = [
        text
        for row in board.rows
        for c in board.columns
        if c.role != "group" and (text := row.cells.get(c.key, ""))
    ]
    assert effects.count("NE") == ne and len(effects) == 2
    model = [n for n in table.notes if n.startswith("Difference in means")]
    said = "Difference in means: analysis of covariance with base, all groups in one "
    assert model == ([f"{said}model."] if gone == "B" else [])


def test_an_adjusted_p_value_at_a_visit_without_values() -> None:
    table = over(START, "d").stats("mean").p_values(adjust="base")
    p = table._board.columns[-1].key
    assert table._board.rows[0].cells[p] == "NE"
    assert table._board.rows[1].cells[p] != "NE"


def test_the_sign_for_no_value_is_explained() -> None:
    assert "NE, not estimable" in over().stats("mean").notes[-1]
    assert "NE, not estimable" not in str(over(at=0).stats("mean").notes)
    empty = over().stats("mean").stats(no_value="")
    assert not any("cannot" in note for note in empty.notes)


def test_the_figure_of_a_table_without_a_comparison() -> None:
    with pytest.raises(ts.InputError, match=r"ts\.plot\.means"):
        over().plot()


def test_a_change_prints_with_the_decimals_of_the_value() -> None:
    lab = LAB.assign(x=[50, 53, 61, 60, 40, 44, 45])
    lab["pct"] = [None, 6.0, None, -100 / 61, None, 10.0, None]
    got = over(lab, ["x", "pct"], across="values").stats("mean")
    assert rows(got)[1] == (0, "4", ["56.5", "2.2", "44.0", "10.0"])


def test_a_change_is_recognized_in_every_test_although_the_file_was_rounded() -> None:
    # 8 significant digits, as SAS exports write them: 140 - 12.666667 is not 127.33333.
    pressure = {
        "SYSBP": ([140, 135.66667, 151.33333], [-12.666667, 4.3333333, -9.6666667]),
        "PULSE": ([70, 65.666667, 81.333333], [-2.6666667, 4.3333333, -9.6666667]),
    }
    data = pd.DataFrame(
        [
            (who, test, week, float(f"{start + week * add:.8g}"), add if week else None)
            for test, (starts, adds) in pressure.items()
            for who, (start, add) in enumerate(zip(starts, adds, strict=True))
            for week in (0, 1)
        ],
        columns=["id", "test", "week", "x", "change"],
    )
    table = ts.over_time(
        data, ["x", "change"], time="week", id="id", within="test", across="values"
    ).stats("mean")
    assert [cells for _, label, cells in rows(table) if label == "1"] == [
        ["69.7", "-2.7"],
        ["136.3", "-6.0"],
    ]


def test_several_tests_without_within_stop_with_the_way_to_show_them_all() -> None:
    two = pd.concat([LAB.assign(test=name) for name in ("ALT", "AST")])
    with pytest.raises(
        ts.InputError, match=r"within='test' for one block each"
    ) as said:
        over(two).cell("0")
    assert "where={'test': 'AST'}" in str(said.value)
    assert len(rows(over(two, within="test").stats("mean"))) > 4
    # Another block is already there: both are in the advice
    four = pd.concat([two.assign(place=name) for name in ("Lying", "Standing")])
    with pytest.raises(ts.InputError, match=r"within=\['test', 'place'\]"):
        over(four, within="test").cell("0")


# ---- the CDISC pilot study

# Table 14-6.01 of the report: n, mean and SD of the value, mean and SD of the change
ALT = """
0   86 17.6  9.22                82 18.0  8.72             84 19.2 10.05
2   83 18.0 12.53  0.2  7.90     80 20.9 10.55  2.8 8.18   78 21.0  8.87  1.6  6.83
4   79 18.7 12.91  0.7  8.66     72 17.5  7.66 -0.7 5.08   72 21.3  9.51  2.1  7.08
6   73 17.0  9.92 -0.3  7.78     62 17.0  7.98 -0.8 4.87   66 21.2  9.49  1.6  6.11
8   72 16.7  9.34 -1.1  5.05     60 17.6  7.86  0.2 5.45   56 22.8 17.49  3.2 17.24
12  67 18.0  9.16  0.0  8.07     51 18.5 12.68  0.1 9.27   50 21.0 10.18  0.7  8.74
16  68 17.1  7.39 -0.8  7.94     42 17.3  7.51  0.7 5.80   37 19.6  7.61 -0.3  7.58
20  65 16.1  6.56 -1.9  7.49     30 16.7  6.33  0.9 4.77   31 19.6  6.82 -0.3  8.63
24  57 17.9 15.61 -0.3 16.62     26 18.2  9.17  1.6 5.66   30 21.0  8.70  0.2  8.25
26  57 16.0  5.98 -2.1  7.70     25 17.8  9.51  1.5 6.26   27 18.9  7.02 -2.0  7.01
99  84 18.1 16.74  0.4 15.40     82 18.3  8.26  0.3 7.25   80 19.5  7.44  0.1  8.08
"""


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_laboratory_values_of_the_pilot_study(engine: str) -> None:
    subjects = ts.subject_data(
        pilot("adsl", engine), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    wanted = [[float(x) for x in line.split()] for line in ALT.strip().splitlines()]
    result = subjects.over_time(
        pilot("adlbc", engine), ["AVAL", "CHG"], time="AVISITN", across="values",
        where={"PARAMCD": "ALT"}, levels={"AVISITN": [int(w[0]) for w in wanted]},
    )  # fmt: skip
    result = result.stats(["n", "mean", "sd"]).precision(mean=".1f", sd=".2f")
    found: dict[int, list[float]] = {}
    frame = result.numbers
    each = frame.to_dict("records") if engine == "pandas" else frame.to_dicts()
    both = (("AVAL", ("n", "mean", "sd")), ("CHG", ("mean", "sd")))
    texts = {(r["within"], r["group"], r["column"], r["statistic"]): r for r in each}
    for week, *_ in wanted:
        cells = [
            (arm, column, name)
            for arm in ARMS
            for column, names in both
            for name in names
            if week or column == "AVAL"
        ]
        found[int(week)] = [
            float(texts[f"AVISITN = {int(week)}", *cell]["text"]) for cell in cells
        ]
    assert found == {int(week): rest for week, *rest in wanted}


def test_blood_pressure_needs_the_position() -> None:
    subjects = ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    advs = pilot("advs")
    options = {"time": "AVISIT", "where": {"PARAMCD": "SYSBP"}}
    with pytest.raises(ts.InputError, match="ATPT tells them apart"):
        subjects.over_time(advs, "AVAL", **options).cell("Week 24")
    result = subjects.over_time(advs, "AVAL", within="ATPT", **options)
    result = result.stats("n, mean, sd, median, min, max").precision(".1f", sd=".2f")
    # Table 14-7.01 of the report
    row = "AFTER LYING DOWN FOR 5 MINUTES > Week 24"
    assert result.cell(row, "Placebo") == "59, 135.8, 17.30, 131.0, 100.0, 180.0"


def test_rows_without_a_visit_do_not_hide_the_column_that_tells_them_apart() -> None:
    twice = pd.concat([LAB.assign(place=p) for p in ("Lying", "Standing")])
    lost = pd.concat([twice.assign(week=None)] * 2)  # no visit: not in the table
    with pytest.raises(ts.InputError, match="place tells them apart"):
        over(pd.concat([twice, lost]), time="week").cell("0")


# ---- choices that the layouts above do not use

NAMED = LAB.assign(visit=LAB["week"].map({0: "Baseline", 4: "Week 4"}))


def test_visits_by_name_and_by_the_number_of_the_partner_column() -> None:
    one = over(NAMED, time="visit", at=["Week 4"]).stats("mean (sd)")
    assert rows(one) == [(0, "Week 4", ["8.00 (1.414)", "NE"])]
    numbers = NAMED.assign(visitN=NAMED["week"])
    assert rows(over(numbers, time="visit", at=[4]).stats("mean (sd)")) == rows(one)


def test_percent_of_the_line() -> None:
    table = over(columns="c", percent_of="row")
    assert rows(table)[:3] == [
        (0, "0", ["", ""]),
        (1, "CR", ["1 (50.0)", "1 (50.0)"]),
        (1, "PR", ["1 (50.0)", "1 (50.0)"]),
    ]
    assert rows(table)[4:6] == [
        (1, "CR", ["0", "1 (100)"]),
        (1, "PR", ["1 (100)", "0"]),
    ]
    assert "Percentages are based on all subjects in the row." in table.notes


def test_the_rows_behind_a_cell() -> None:
    table = over(columns="c", at=[0])
    found = table.rows_behind("PR", "B")
    assert found[["who", "week", "c"]].to_numpy().tolist() == [[4, 0, "PR"]]
    assert table.rows_behind("CR", "A")["who"].tolist() == [1]


def test_several_cells_of_a_category_stand_below_it() -> None:
    table = over(columns="c", at=[4]).stats(categories=["n", "%"])
    assert rows(table)[1:7] == [
        (1, "CR", ["", ""]), (2, "n", ["0", "1"]), (2, "%", ["0", "100"]),
        (1, "PR", ["", ""]), (2, "n", ["1", "0"]), (2, "%", ["100", "0"]),
    ]  # fmt: skip


def test_a_block_shows_all_levels_that_were_named() -> None:
    data = LAB.assign(site=[1, 1, 2, 2, 1, 1, 1])
    table = over(data, columns="c", within="site", at=[0])
    assert rows(table) == [
        (0, "1", ["N = 1", "N = 2"]), (1, "0", ["", ""]),
        (2, "CR", ["1 (100)", "1 (50.0)"]), (2, "PR", ["0", "1 (50.0)"]),
        (0, "2", ["N = 1", "N = 0"]), (1, "0", ["", ""]), (2, "CR", ["0", "0"]),
        (2, "PR", ["1 (100)", "0"]),
    ]  # fmt: skip


def test_a_second_column_that_is_no_change_has_its_own_decimals() -> None:
    other = LAB.assign(y=[1, 5, 9, 2, 8, 3, 4])
    table = over(other, ["x", "y"], across="values", at=[0]).stats("median")
    assert rows(table)[-1][2] == ["5.65", "5.0", "5.75", "6.0"]
    # One value is too few to tell: again its own decimals
    single = LAB.assign(y=[None, 5, *[None] * 5])
    table = over(single, ["x", "y"], across="values", at=[4]).stats("median")
    assert rows(table)[-1][2][:2] == ["8.00", "5.0"]


@pytest.mark.parametrize(
    ("options", "text"),
    [
        ({"time": None}, "time=: name the column with the visit"),
        ({"time": "visit", "at": ["Week 5"]}, "Did you mean 'Week 4'"),
        ({"time": "visit", "at": [4]}, "visit is text, so [4] does not fit"),
        ({"columns": []}, "Name at least one column"),
        ({"columns": "day"}, "day holds dates"),
        ({"columns": ["x", "c"], "across": "values"}, "and c is text"),
    ],
)
def test_more_wrong_calls(options: Any, text: str) -> None:
    data = NAMED.assign(day=pd.Timestamp("2026-01-01"))
    with pytest.raises(ts.InputError, match=re.escape(text)):
        over(data, **options).cell("0")


def test_the_advice_keeps_one_row_of_every_subject_at_every_visit() -> None:
    # The name of the reading (A1, R1, A2, R2) differs at each visit, the reader not.
    rows = [
        (who, visit, f"{reader}{visit}", name, value)
        for who in (1, 2, 3)
        for visit in (6, 12)
        for reader, name, value in (("A", "site", 10 + who), ("R", "center", 20 + who))
    ]
    names = ["id", "week", "reading", "reader", "x"]
    data = pd.DataFrame(rows, columns=names)
    with pytest.raises(ts.InputError, match="reader tells them apart") as said:
        ts.over_time(data, "x", time="week", id="id")
    assert "where={'reader': 'center'}" in str(said.value)
    ts.over_time(data, "x", time="week", id="id", where={"reader": "site"})


def test_the_advice_is_never_a_date_a_result_or_a_number_of_the_row() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 1, 2, 2, 3, 3],
            "week": [1] * 6,
            "x": [1.0, 2, 3, 4, 5, 6],
            "text": ["1", "2", "3", "4", "5", "6"],
            "day": pd.date_range("2024-01-01", periods=6),
        }
    )
    with pytest.raises(ts.InputError, match="No single column tells them apart"):
        ts.over_time(data, "x", time="week", id="id")


def test_a_flag_that_keeps_one_row_is_the_advice() -> None:
    # Three rows of a subject, one of them for the analysis.
    data = pd.DataFrame(
        {
            "id": [1, 1, 1, 2, 2, 2],
            "week": [1] * 6,
            "x": [1.0, 2, 3, 4, 5, 6],
            "used": [None, None, "Y", None, "Y", None],
        }
    )
    with pytest.raises(ts.InputError, match="Keep one: ") as said:
        ts.over_time(data, "x", time="week", id="id")
    assert "where={'used': 'Y'} leaves one row for each" in str(said.value)


def test_a_visit_without_a_time_point_keeps_its_rows() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2] * 4,
            "visit": ["Base"] * 2 + ["Day 1"] * 6,
            "tp": [None, None, None, None, "1 h", "1 h", "2 h", "2 h"],
            "x": [1.0, 3, 2, 4, 3, 5, 4, 6],
            "grade": [*"abababab"],
        }
    )
    for empty in (None, ""):
        table = ts.over_time(
            data.assign(tp=data["tp"].where(data["tp"].notna(), empty)),
            "x",
            time=["visit", "tp"],
            id="id",
        ).stats("mean")
        assert table.frame[["label", "All"]].to_numpy().tolist() == [
            ["Base", "2.0"], ["Day 1", "3.0"], ["1 h", "4.0"], ["2 h", "5.0"],
        ]  # fmt: skip
        assert "xcluded" not in str(table)
        frame = table.headings("column").frame
        assert [*frame["label_1"]] == ["Base", "Day 1", "", ""]
        assert [*frame["label_2"]] == ["", "", "1 h", "2 h"]
        every = table.headings("repeat").frame
        assert [*every["label_1"]] == ["Base"] + ["Day 1"] * 3
    # several rows for each visit
    for what, first in (("x", "n"), ("grade", "a")):
        frame = ts.over_time(data, what, time=["visit", "tp"], id="id")
        frame = frame.headings("repeat").frame
        assert [*frame.columns[:3]] == ["label_1", "label_2", "label_3"]
        assert [*frame.iloc[0, :3]] == ["Base", "", first]
        assert [*frame["label_2"].unique()] == ["", "1 h", "2 h"]
