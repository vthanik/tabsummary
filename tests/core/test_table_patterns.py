"""``"LB*"``: many variables in one word, in names, ``stats=`` and ``levels=``."""

import pandas as pd
import pytest
from table_data import only_page, stops

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5],
        "arm": ["A", "A", "A", "B", "B"],
        "LBALT": [10.0, 20.0, 60.0, 30.0, 50.0],
        "LBAST": [1.0, 2.0, 3.0, 4.0, 6.0],
        "AGE": [40.0, 50.0, 60.0, 70.0, 80.0],
        "LBCRP": [5.0, 7.0, 9.0, 8.0, 10.0],
        "NRALT": ["LOW", "HIGH", "LOW", "NORMAL", "LOW"],
        "NRAST": ["NORMAL", "LOW", "HIGH", "HIGH", "HIGH"],
    }
)
NR = ["LOW", "NORMAL", "HIGH"]


def study(**words):
    return ts.subject_data(PEOPLE, id="id", by="arm", **words)


def rows(table):
    return [[label.strip(), *cells] for label, cells in only_page(table).rows]


def test_a_pattern_is_every_variable_that_fits_in_the_order_of_the_data():
    # means by hand: ALT 90/3, 80/2; AST 6/3, 10/2; CRP 21/3, 18/2
    assert rows(study().table().add_summary("LB*", stats="mean")) == [
        ["LBALT", "30.0", "40.0"],
        ["LBAST", "2.0", "5.0"],
        ["LBCRP", "7.0", "9.0"],
    ]


@pytest.mark.parametrize(
    ("said", "order"),
    [
        (["LBCRP", "LB*"], ["LBCRP", "LBALT", "LBAST"]),
        (["LB*", "LBALT"], ["LBALT", "LBAST", "LBCRP"]),
        (["AGE", "*BAST", "LB*"], ["AGE", "LBAST", "LBALT", "LBCRP"]),
        (["LB*T"], ["LBALT", "LBAST"]),
    ],
)
def test_a_variable_prints_once_where_it_is_named_first(said, order):
    shown = rows(study().table().add_summary(*said, stats="mean"))
    assert [row[0] for row in shown] == order


def test_add_count_takes_patterns_and_levels_give_the_order():
    table = study().table(levels={"NR*": NR}).add_count("NR*", stats="n")
    one = study().table(levels={"NRALT": NR, "NRAST": NR})
    assert rows(table) == rows(one.add_count("NRALT", "NRAST", stats="n"))
    assert [row[0] for row in rows(table) if any(row[1:])] == NR * 2


def test_the_levels_of_the_subject_data_take_patterns_too():
    table = study(levels={"NR*": NR}).table().add_count("NR*", stats="n")
    assert [row[0] for row in rows(table) if any(row[1:])] == NR * 2


def test_levels_of_the_subject_data_fit_the_columns_of_other_data():
    records = PEOPLE[["id", "NRALT", "NRAST"]]
    people = PEOPLE[["id", "arm"]]
    ours = ts.subject_data(people, id="id", by="arm", levels={"NR*": NR})
    table = ours.table(records).add_count("NRALT", stats="n")
    assert [row[0] for row in rows(table)] == NR


def test_levels_fit_the_data_of_one_step():
    people = ts.subject_data(PEOPLE[["id", "arm"]], id="id", by="arm")
    table = people.table(levels={"NR*": NR}).add_count(
        "NRAST", data=PEOPLE[["id", "NRAST"]], stats="n"
    )
    assert [row[0] for row in rows(table)] == NR


def test_the_exact_name_wins_over_the_pattern():
    levels = {"NRALT": NR[::-1], "NR*": NR}
    table = study().table(levels=levels).add_count("NR*", stats="n")
    assert [row[0] for row in rows(table) if any(row[1:])] == NR[::-1] + NR


def test_the_table_wins_over_the_subject_data_also_with_a_pattern():
    table = study(levels={"NRALT": NR[::-1]}).table(levels={"NR*": NR})
    assert [row[0] for row in rows(table.add_count("NRALT", stats="n"))] == NR


def test_statistics_for_a_pattern_and_the_usual_ones_for_the_rest():
    table = study().table(summary_stats="mean")
    shown = table.add_summary("AGE", "LB*", stats={"LB*": "max"})
    assert rows(shown) == [
        ["AGE, mean", "50.0", "75.0"],
        ["LBALT, max", "60", "50"],
        ["LBAST, max", "3", "6"],
        ["LBCRP, max", "9", "10"],
    ]


def test_the_exact_name_has_its_own_statistics():
    stats = {"LB*": "max", "LBAST": "min"}
    shown = rows(study().table().add_summary("LB*", stats=stats))
    assert [row[1] for row in shown] == ["60", "1", "9"]


def test_lists_and_single_statistics_stand_below_each_other():
    stats = {"LBA*": ["n", "mean"], "LBCRP": "mean"}
    table = study().table().add_summary("LB*", stats=stats)
    long = study().table().add_summary("LBALT", "LBAST", stats=["n", "mean"])
    assert rows(table) == rows(long.add_summary("LBCRP", stats="mean"))


def test_counts_take_statistics_by_pattern():
    table = study().table(levels={"NR*": NR})
    short = table.add_count("NR*", stats={"*ALT": "n", "*AST": "percent"})
    long = table.add_count("NRALT", stats="n").add_count("NRAST", stats="percent")
    assert [r[1:] for r in rows(short)] == [r[1:] for r in rows(long)]


def test_all_rows_with_statistics_by_pattern():
    table = study().table().add_all("LB*", stats={"LBA*": "max", "LBCRP": "min"})
    assert [row[1] for row in rows(table)] == ["60", "3", "5"]


def test_a_star_in_the_text_of_a_row_is_a_letter():
    table = study().table().add_summary("AGE", stats={"Mean (SD) *": "mean (sd)"})
    assert rows(table)[-1][0].strip() == "Mean (SD) *"


def test_a_column_with_a_star_in_its_name_is_a_name():
    data = PEOPLE.rename(columns={"LBALT": "LB*"})
    table = ts.subject_data(data, id="id", by="arm").table()
    assert [row[0] for row in rows(table.add_summary("LB*", stats="mean"))] == ["LB*"]


def test_a_pattern_that_finds_nothing_stops():
    table = study().table()
    for call in (
        lambda: table.add_summary("XX*"),
        lambda: table.add_count("lb*"),
        lambda: table.add_summary("LB*", stats={"XX*": "mean"}),
        lambda: table.add_summary("LB*", stats={"LB*": "mean", "XX*": "max"}),
        lambda: study().table(levels={"XX*": NR}).add_count("NRALT").pages,
    ):
        stops(call, "no variable fits", "upper and lower case")


def test_a_key_beside_a_pattern_is_a_variable_of_the_step():
    stops(
        lambda: study().table().add_summary("LB*", stats={"LB*": "max", "AGE": "min"}),
        "no variable 'AGE'", "LBALT, LBAST, LBCRP",
    )  # fmt: skip


def test_two_patterns_that_disagree_stop():
    stops(
        lambda: study().table().add_summary("LB*", stats={"LB*": "max", "*T": "min"}),
        'stats=: "LB\\*" and "\\*T"', "LBALT",
    )  # fmt: skip
    stops(
        lambda: study().table(levels={"NR*": NR, "*ALT": NR[::-1]}).add_count("NRALT"),
        'levels=: "NR\\*" and "\\*ALT"', "NRALT",
    )  # fmt: skip


def test_two_patterns_that_agree_are_no_question():
    stats = {"LB*": "max", "*T": "max"}
    assert len(rows(study().table().add_summary("LB*", stats=stats))) == 3


def test_a_list_of_yes_no_variables_takes_patterns():
    data = PEOPLE[["id", "arm"]].assign(
        DIABFL=["Y", "N", "N", "Y", "Y"], HYPFL=["N", "N", "N", "Y", "N"]
    )
    table = ts.subject_data(data, id="id", by="arm").table()
    assert rows(table.add_count(rows=["*FL"], stats="n")) == [
        ["DIABFL", "1", "2"],
        ["HYPFL", "0", "1"],
    ]


def test_a_figure_has_the_levels_of_a_pattern_of_the_subject_data():
    short, long = study(levels={"NR*": NR}), study(levels={"NRALT": NR})
    bars = [x.plot.bars("NRALT").numbers for x in (short, long)]
    assert str(bars[0]) == str(bars[1])
    assert str(bars[0]) != str(study().plot.bars("NRALT").numbers)


def test_blocks_that_are_put_together_have_the_same_levels():
    short, long = study(levels={"NR*": NR}), study(levels={"NRALT": NR})
    both = [
        ts.concat({"ALT": x.table().add_count("NRALT"), "Age": x.table()
                   .add_summary("AGE")}) for x in (short, long)
    ]  # fmt: skip
    assert rows(both[0]) == rows(both[1])


def test_a_rate_takes_patterns_but_one_set_of_statistics():
    stops(
        lambda: study().table().add_rate(
            "NR*", count="subjects", time="AGE", time_unit="days",
            stats={"NR*": "rate"}
        ),
        "the key is the label of a row", "NR\\*",
    )  # fmt: skip


def test_a_pattern_fits_the_whole_name():
    data = PEOPLE[["id", "arm"]].assign(DIABFL="Y", DTHFLAG="N", FL="Y")
    table = ts.subject_data(data, id="id", by="arm").table()
    shown = rows(table.add_count(rows=["*FL"], stats="n"))
    assert [row[0] for row in shown] == ["DIABFL", "FL"]


WRONG = PEOPLE.assign(ALTIND=["H", "N", "N", "N", "H"], AREA=["X", "Y", "X", "Y", "Y"])
SAID = (r"levels=: the pattern 'A\*' also fits AREA", "'X', 'Y'")


def test_levels_of_a_pattern_stop_at_a_variable_without_any_of_them():
    levels = {"A*": ["H", "N", "L"]}
    data = WRONG.drop(columns="AGE")
    one = lambda **words: ts.table(data, id="id", **words)  # noqa: E731
    stops(lambda: one(columns="AREA", levels=levels).add_count("ALTIND"), *SAID)
    stops(lambda: one(levels=levels).add_count("ALTIND"), *SAID)
    stops(lambda: ts.subject_data(data, id="id", levels=levels), *SAID)
    people = ts.subject_data(data, id="id", by="AREA")
    stops(lambda: people.table(levels=levels), *SAID)
    classes = {"A*": {"High": "H", "Other": ["N", "L"]}}
    stops(lambda: one(levels=classes).add_count("ALTIND"), *SAID)


def test_a_planned_value_or_an_empty_variable_is_no_mistake():
    data = PEOPLE[["id", "arm"]].assign(
        XA=["H", "N", "N", "N", "N"],
        XB=["N"] * 5,
        XC=None,
        XD=["H", "L", "Z", "Z", "Z"],
    )
    levels = {"X*": ["H", "N", "L"]}
    table = ts.table(data, id="id", levels=levels).add_count("X*", stats="n")
    assert [row[1] for row in rows(table)[1:4]] == ["1", "4", "0"]
    # The values of somebody whom where= leaves out are no mistake either.
    some = ts.subject_data(data, id="id", where={"XD": "Z"})
    assert some.table(levels={"XA": ["H", "N"], "XD*": ["H", "L"]}).add_count("XA")
    # The name itself may hold none of them, and then its rows show 0.
    exact = ts.table(data, id="id", levels={"XB": ["H", "L"]}).add_count(
        "XB", stats="n"
    )
    assert [row[1] for row in rows(exact)] == ["0", "0"]


def test_levels_of_the_subject_data_stop_only_the_tables_that_use_the_variable():
    people = ts.subject_data(
        PEOPLE[["id", "arm"]], id="id", by="arm", levels={"A*": ["H", "N"]}
    )
    records = WRONG[["id", "ALTIND", "AREA"]]
    assert rows(people.table(records).add_count("ALTIND"))
    stops(lambda: people.table(records).add_count("AREA"), *SAID)
    stops(lambda: people.table(records, row_groups="AREA").add_count("ALTIND"), *SAID)
