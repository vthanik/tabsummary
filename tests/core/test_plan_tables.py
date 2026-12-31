"""The tables that the plan shows, number by number, and whole tables counted again.

The expected numbers are those printed in the plan (SAS, R, or counted by hand). The
second half counts whole tables again with plain pandas.
"""

import ast
import io
import re
import tokenize
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from make import labels, row
from pilot import pilot

import tabsummary as ts

ARMS = {
    "Placebo": "Placebo",
    "Low Dose": "Xanomeline Low Dose",
    "High Dose": "Xanomeline High Dose",
}
TERMS = {"AEBODSYS": "Class", "AEDECOD": "Term"}
TREATED = {"TRTEMFL": "Y"}


def safety(**words):
    return ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", levels={"TRT01A": ARMS}, **words
    )


def week8():
    lab = pilot("adlbc")
    keep = lab["PARAMCD"].isin(["ALT", "K"]) & (lab["AVISIT"].str.strip() == "Week 8")
    return lab[keep]


def rows(table) -> dict[str, list[str]]:
    """Each row name and its cells."""
    keys = [c.key for c in table._board.columns]
    return {
        ("  " * r.indent + r.label): [r.cells.get(k, "") for k in keys]
        for r in table._board.rows
    }


# ---- section 1


def test_six_patients():
    adsl = pd.DataFrame(
        {
            "USUBJID": ["01", "02", "03", "04", "05", "06"],
            "TRT01A": ["Placebo"] * 3 + ["Drug"] * 3,
            "AGE": [60, 70, 65, 62, 71, 68],
        }
    )
    adae = pd.DataFrame(
        {
            "USUBJID": ["01", "04", "04", "05", "05"],
            "TRTA": ["Placebo"] + ["Drug"] * 4,
            "AEDECOD": ["Headache"] * 4 + ["Nausea"],
        }
    )
    patients = (
        ts.subject_data(
            adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Placebo", "Drug"]}
        )
        .stats("mean (sd)")
        .precision(sd="data+1", percent=".0%")
    )
    age = patients.summary({"AGE": "Age"})
    assert rows(age) == {"Age, mean (SD)": ["65.0 (5.0)", "67.0 (4.6)"]}
    assert [c.count for c in age._board.columns] == [3, 3]
    assert rows(patients.counts(adae, {"AEDECOD": "Term"})) == {
        "Headache": ["1 (33%)", "2 (67%)"],
        "Nausea": ["0", "1 (33%)"],
    }


def test_demographics_with_nothing_written():
    assert rows(safety().summary(["AGE", "SEX"])) == {
        "AGE": ["", "", ""],
        "  n": ["86", "84", "84"],
        "  Mean (SD)": ["75.2 (8.59)", "75.7 (8.29)", "74.4 (7.89)"],
        "  Median": ["76.0", "77.5", "76.0"],
        "  Min, Max": ["52, 89", "51, 88", "56, 88"],
        "SEX, n (%)": ["", "", ""],
        "  F": ["53 (61.6)", "50 (59.5)", "40 (47.6)"],
        "  M": ["33 (38.4)", "34 (40.5)", "44 (52.4)"],
    }


def test_demographics_in_another_way():
    people = safety().stats("mean (sd)").precision(sd="data+1", percent=".0%")
    assert rows(people.summary(["AGE", "SEX"])) == {
        "AGE, mean (SD)": ["75.2 (8.6)", "75.7 (8.3)", "74.4 (7.9)"],
        "SEX, n (%)": ["", "", ""],
        "  F": ["53 (62%)", "50 (60%)", "40 (48%)"],
        "  M": ["33 (38%)", "34 (40%)", "44 (52%)"],
    }


def test_labels_of_the_file():
    names = {"AGE": "Age", "WEIGHTBL": "Baseline Weight (kg)", "SEX": "Sex"}
    study = safety(labels=names)
    found = study.summary(["AGE", "WEIGHTBL", "SEX"], missing=True).stats("mean (sd)")
    assert labels(found)[:4] == [
        "Age, mean (SD)",
        "Baseline Weight (kg), mean (SD)",
        "Baseline Weight (kg), missing",
        "Sex, n (%)",
    ]
    weight = ["62.8 (12.77)", "67.3 (14.12)", "70.0 (14.65)"]
    assert rows(found)["Baseline Weight (kg), mean (SD)"] == weight


def test_cells_of_categories():
    sex = safety().summary("SEX")
    assert rows(sex.stats(categories="n"))["  F"] == ["53", "50", "40"]
    whole = ["53/86 (61.6)", "50/84 (59.5)", "40/84 (47.6)"]
    assert rows(sex.stats(categories="n/N (%)"))["  F"] == whole
    events = safety().counts(pilot("adae"), {"AEDECOD": "Term"}, where=TREATED)
    events = events.stats(categories="n (%) [events]")
    assert row(events, "PRURITUS") == [
        "8 (9.3) [11]",
        "21 (25.0) [31]",
        "26 (31.0) [38]",
    ]
    assert row(events, "HYPERHIDROSIS") == [
        "2 (2.3) [2]",
        "4 (4.8) [5]",
        "8 (9.5) [10]",
    ]


def test_the_group_comes_from_the_subject():
    dose = {"Placebo": "0 mg", "Xanomeline Low Dose": "54 mg"}
    adsl = pilot("adsl")
    adsl = adsl.assign(DOSGRP=adsl["TRT01A"].map(dose).fillna("81 mg"))
    people = ts.subject_data(adsl, id="USUBJID", by="DOSGRP")
    found = people.counts(pilot("adae"), "AEDECOD", where=TREATED)
    assert [(c.key, c.count) for c in found._board.columns] == [
        ("0 mg", 86),
        ("54 mg", 84),
        ("81 mg", 84),
    ]
    assert row(found, "PRURITUS") == ["8 (9.3)", "21 (25.0)", "26 (31.0)"]
    assert row(found, "ERYTHEMA") == ["8 (9.3)", "14 (16.7)", "14 (16.7)"]


# ---- section 2: the table of an article, checked in R


def test_the_journal_table():
    lung = pytest.importorskip("lifelines.datasets").load_lung()
    lung = lung.rename(columns={"wt.loss": "wt_loss", "ph.ecog": "ph_ecog"})
    lung["sex"] = lung["sex"].map({1: "Men", 2: "Women"})
    found = (
        ts.summary(
            lung,
            {"age": "Age (years)", "wt_loss": "Weight loss (pounds)"},
            by="sex",
            flags={"ECOG 2 or more": {"ph_ecog": ">=2"}},
            missing=True,
        )
        .stats({"age": "mean (sd)", "wt_loss": "median (q1, q3)"})
        .precision(sd="data+1", percent=".0%", p=".2f")
        .p_values()
    )
    assert rows(found) == {
        "Age (years), mean (SD)": ["63.3 (9.1)", "61.1 (8.8)", "0.06"],
        "Weight loss (pounds), median (Q1, Q3)": [
            "8.0 (0.5, 19.0)",
            "4.0 (0.0, 11.0)",
            "0.03",
        ],
        "Weight loss (pounds), missing": ["10", "4", ""],
        "ECOG 2 or more, n (%)": ["30 (22%)", "21 (23%)", "0.80"],
    }


# ---- section 3


def test_two_laboratory_tests():
    found = (
        safety()
        .summary(week8(), "AVAL", within="PARAMCD")
        .stats(["n", "mean (sd)", "geometric mean"])
        .precision(".3g")
        .stats({"PARAMCD": {"K": "Middle: {median:.2f} ({min:.2f}, {max:.2f})"}})
    )
    assert rows(found) == {
        "ALT": ["", "", ""],
        "  n": ["72", "60", "56"],
        "  Mean (SD)": ["16.7 (9.34)", "17.6 (7.86)", "22.8 (17.5)"],
        "  Geometric mean": ["15.0", "16.1", "19.9"],
        "K": ["", "", ""],
        "  Middle": ["4.10 (3.50, 5.10)", "4.30 (3.40, 5.30)", "4.30 (3.50, 5.40)"],
    }


@pytest.mark.parametrize(
    ("step", "alt", "potassium"),
    [
        (lambda t: t, "16.7 (9.34)", "4.18 (0.372)"),
        (lambda t: t.precision(sd="data+1"), "16.7 (9.3)", "4.18 (0.37)"),
        (
            lambda t: t.precision({"PARAMCD": {"K": ".1f"}}),
            "16.7 (9.34)",
            "4.2 (0.4)",
        ),
    ],
)
def test_precision_for_one_laboratory_test(step, alt, potassium):
    found = safety().summary(week8(), "AVAL", within="PARAMCD").stats("mean (sd)")
    found = step(found)
    assert found.cell("ALT > Mean (SD)", "Placebo") == alt
    assert found.cell("K > Mean (SD)", "Placebo") == potassium


def test_geometric_statistics_as_r():
    alt = week8()[lambda d: d["PARAMCD"] == "ALT"]
    words = ["n", "mean (sd)", "cv", "geometric mean (ci)", "geometric sd"]
    found = safety().summary(alt, "AVAL").stats([*words, "geometric cv"])
    assert list(rows(found.precision(".3g")).values())[1:] == [
        ["72", "60", "56"],
        ["16.7 (9.34)", "17.6 (7.86)", "22.8 (17.5)"],
        ["55.9", "44.6", "76.8"],
        ["15.0 (13.6, 16.7)", "16.1 (14.4, 18.1)", "19.9 (17.5, 22.5)"],
        ["1.55", "1.54", "1.59"],
        ["45.8", "45.4", "49.0"],
    ]


# ---- section 6: the tables 1 to 10


def test_the_worst_severity():
    found = safety().counts(
        pilot("adae"),
        {"AEDECOD": "Term", "AESEV": "Severity"},
        where=TREATED,
        highest="AESEV",
        levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
        top_rows={"Any event": "any"},
    )
    expected = {
        "Any event": ["65 (75.6)", "77 (91.7)", "76 (90.5)"],
        "Any event > Mild": ["36 (41.9)", "19 (22.6)", "22 (26.2)"],
        "Any event > Moderate": ["24 (27.9)", "42 (50.0)", "46 (54.8)"],
        "Any event > Severe": ["5 (5.8)", "16 (19.0)", "8 (9.5)"],
        "PRURITUS": ["8 (9.3)", "21 (25.0)", "26 (31.0)"],
        "PRURITUS > Mild": ["7 (8.1)", "9 (10.7)", "17 (20.2)"],
        "PRURITUS > Moderate": ["1 (1.2)", "11 (13.1)", "9 (10.7)"],
        "PRURITUS > Severe": ["0", "1 (1.2)", "0"],
    }
    assert {name: row(found, name) for name in expected} == expected
    first = [int(c.split()[0]) for c in row(found, "Any event")]
    parts = [[int(c.split()[0]) for c in r] for r in list(expected.values())[1:4]]
    assert first == [sum(c) for c in zip(*parts, strict=True)]


def test_percent_of_men():
    found = (
        safety()
        .counts(
            pilot("adae"),
            {"AEDECOD": "Term"},
            where=TREATED,
            at_risk={"BENIGN PROSTATIC HYPERPLASIA": {"SEX": "M"}},
        )
        .stats(categories="n/N (%)")
    )
    men = ["1/33 (3.0)", "0/34", "1/44 (2.3)"]
    assert row(found, "BENIGN PROSTATIC HYPERPLASIA") == men
    assert row(found, "PRURITUS")[0] == "8/86 (9.3)"


def test_an_empty_answer_can_count():
    flags = {
        "With": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Without": {"AEREL": ["PROBABLE", "POSSIBLE"]},
    }
    found = safety().counts(pilot("adae"), flags=flags, where=TREATED)
    assert found.cell("With", "Low Dose").startswith("73 ")
    assert found.cell("Without", "Low Dose").startswith("72 ")
    assert "With: includes 2 subjects with a missing value." in found.notes


def test_percent_of_those_with_an_event():
    found = safety().counts(
        pilot("adae"),
        "AEDECOD",
        where=TREATED,
        percent_of="any event",
        top_rows={"Any event": "any"},
    )
    assert row(found, "PRURITUS") == ["8 (12.3)", "21 (27.3)", "26 (34.2)"]
    assert row(found, "Any event") == ["65 (75.6)", "77 (91.7)", "76 (90.5)"]


# ---- counted again with plain pandas


def again(arm: str) -> tuple[pd.DataFrame, int]:
    """The treated events of an arm, and its subjects."""
    adsl, adae = pilot("adsl"), pilot("adae")
    ids = set(adsl.loc[adsl["TRT01A"] == ARMS[arm], "USUBJID"])
    return adae[adae["USUBJID"].isin(ids) & (adae["TRTEMFL"] == "Y")], len(ids)


def share(count: int, whole: int) -> str:
    """As SAS prints it, in whole numbers: no float can be on the wrong side."""
    tenths = (2000 * count + whole) // (2 * whole)
    return f"{count} ({tenths // 10}.{tenths % 10})" if count else "0"


def test_every_class_and_term():
    found = safety().counts(pilot("adae"), TERMS, where=TREATED)
    board = found._board
    assert len(board.rows) > 200
    whole = {arm: again(arm) for arm in ARMS}
    seen = []
    for r in board.rows:
        if r.indent == 0:
            above, own = r.label, "AEBODSYS"
        else:
            own = "AEDECOD"
        for arm, (events, count) in whole.items():
            keep = (events["AEBODSYS"] == above) & (events[own] == r.label)
            number = events.loc[keep, "USUBJID"].nunique()
            assert r.cells[arm] == share(number, count), (r.label, arm)
        seen.append((above, r.label if r.indent else None))
    events = pd.concat([e for e, _ in whole.values()])
    pairs = set(zip(events["AEBODSYS"], events["AEDECOD"], strict=True))
    assert set(seen) == pairs | {(c, None) for c in events["AEBODSYS"]}
    assert len(seen) == len(set(seen))


@pytest.mark.parametrize("sort", [None, "High Dose", "events", "alphabet"])
def test_the_order_of_all_rows(sort):
    words = {} if sort is None else {"sort": sort}
    found = safety().counts(pilot("adae"), TERMS, where=TREATED, **words)
    events = [again(arm)[0].assign(ARM=arm) for arm in ARMS]
    events = pd.concat(events, ignore_index=True)

    def key(keep: pd.Series, name: str) -> tuple[int, str]:
        some = events[keep & (events["ARM"] == sort)] if sort in ARMS else events[keep]
        size = {"alphabet": 0, "events": len(some)}
        return -size.get(sort or "", some["USUBJID"].nunique()), name

    expected = []
    classes = {c: key(events["AEBODSYS"] == c, c) for c in set(events["AEBODSYS"])}
    for c in sorted(classes, key=classes.__getitem__):
        same = events["AEBODSYS"] == c
        terms = set(events.loc[same, "AEDECOD"])
        keys = {t: key(same & (events["AEDECOD"] == t), t) for t in terms}
        expected += [c, *("  " + t for t in sorted(keys, key=keys.__getitem__))]
    assert labels(found) == expected


def test_every_number_of_the_demographics():
    adsl = pilot("adsl")
    columns = ["AGE", "HEIGHTBL", "WEIGHTBL", "BMIBL", "MMSETOT", "EDUCLVL"]
    numbers = safety().summary(columns).numbers
    for (column, group), part in numbers.groupby(["column", "group"]):
        values = adsl.loc[adsl["TRT01A"] == ARMS[group], column].dropna()
        ordered = np.sort(values.to_numpy())
        middle = len(ordered) / 2
        expected = {
            "n": len(ordered),
            "mean": ordered.mean(),
            "sd": ordered.std(ddof=1),
            "median": (ordered[int(np.ceil(middle)) - 1] + ordered[int(middle)]) / 2,
            "min": ordered[0],
            "max": ordered[-1],
        }
        got = dict(zip(part["statistic"], part["value"], strict=True))
        assert got == pytest.approx(expected, rel=1e-12), (column, group)
    assert numbers["column"].nunique() == len(columns)


# ---- no names of a standard


def test_other_column_names_give_the_same_tables():
    adsl, adae = pilot("adsl"), pilot("adae")
    other = {c: f"my_{c}" for c in [*adsl, *adae]}  # RACE keeps its number, RACEN

    def tables(rename):
        name = (lambda c: other[c]) if rename else (lambda c: c)
        subjects = adsl.rename(columns=other) if rename else adsl
        events = adae.rename(columns=other) if rename else adae
        people = ts.subject_data(
            subjects,
            id=name("USUBJID"),
            by=name("TRT01A"),
            levels={name("TRT01A"): ARMS},
            total=True,
        )
        first = people.summary({name("AGE"): "Age", name("RACE"): "Race"})
        terms = {name("AEBODSYS"): "Class", name("AEDECOD"): "Term"}
        second = people.counts(
            events, terms, where={name("TRTEMFL"): "Y"}, top_rows={"Any": "any"}
        )
        return str(first.p_values()), str(second.stats(categories="n (%) [events]"))

    for text, same in zip(tables(rename=False), tables(rename=True), strict=True):
        assert text.splitlines() == same.splitlines()


def test_pandas_and_polars_print_the_same():
    adsl, adae = pilot("adsl"), pilot("adae")
    texts = []
    for turn in (lambda d: d, pl.from_pandas):
        people = ts.subject_data(
            turn(adsl), id="USUBJID", by="TRT01A", levels={"TRT01A": ARMS}
        )
        found = people.counts(turn(adae), TERMS, where=TREATED)
        texts.append(str(found) + str(people.summary(["AGE", "RACE", "DISONSDT"])))
    assert texts[0] == texts[1]


def test_the_code_knows_no_names_of_a_standard():
    """They are examples in the help, never a column that is read."""
    known = re.compile(
        r"[\"']?(USUBJID|SUBJID|TRT\w*|AVAL\w*|AVISIT\w*|PARAM(CD|N)?|CHG|PCHG|BASE"
        r"|CNSR|AE[A-Z]{3,}|SAFFL|ITTFL|ANL01FL|ADSL|ADAE|ANRIND|BNRIND)[\"']?"
    )
    files = list(Path(ts.__file__).parent.rglob("*.py"))
    assert len(files) > 20
    found = [
        f"{path.name}:{token.start[0]}: {token.string}"
        for path in files
        for token in tokenize.generate_tokens(io.StringIO(path.read_text()).readline)
        if token.type in (tokenize.NAME, tokenize.STRING)
        and known.fullmatch(token.string)
    ]
    assert found == []


def test_messages_use_words_of_everyday():
    """A reader of an article never saw ``AVAL``. Only the help shows trial data.

    An example is a name in quotes, so a word such as ``PROC MEANS N`` is no hit.
    """
    known = re.compile(
        r"""["'](USUBJID|SUBJID|TRT\w+|AVAL\w*|AVISIT\w*|VISIT|PARAM(CD|N)?|P?CHG|BASE"""
        r"""|CNSR|AE[A-Z]{3,}|A(ST|EN)?DY|\w+FL|[AB]NRIND|DTH\w+|RESP|SITEID|SEX|AGE\w*"""
        r"""|RACE|A1HI)\b|\bad(sl|ae|lb|tte|vs|cm|pp)\b"""
    )
    root = Path(ts.__file__).parent
    found = []
    for path in root.rglob("*.py"):
        nodes = [*ast.walk(ast.parse(path.read_text()))]
        help_texts = {id(n.value) for n in nodes if isinstance(n, ast.Expr)}
        # The help of the parameters that all figures share is written once, here.
        for n in nodes:
            if isinstance(n, ast.AnnAssign | ast.Assign) and n.value:
                names = n.targets if isinstance(n, ast.Assign) else [n.target]
                if {getattr(one, "id", "") for one in names} & {"SAYS", "SOME"}:
                    help_texts |= {id(one) for one in ast.walk(n.value)}
        found += [
            f"{path.relative_to(root)}:{n.lineno}: {n.value}"
            for n in nodes
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            if id(n) not in help_texts and known.search(n.value)
        ]
    assert found == []
