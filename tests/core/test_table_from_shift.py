"""Shift tables and other tables of two columns.

The shifts are typed from the printed report of the CDISC pilot study, tables 14-6.04
and 14-6.05; eye and hair color from the manual of PROC FREQ (``fuller.csv``).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from pilot import pilot
from reference import HOME, expected, same
from scipy import stats
from table_data import only_page, row, share_of, stops

import tabsummary as ts

ORDER = {"Normal": "N", "High": "H"}
RANGES = {"BNRIND": ORDER, "ANRIND": ORDER}


def laboratory(**words: Any) -> Any:
    study = ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    return study.table(pilot("adlbc"), levels=RANGES, **words)


def shifts(table: Any, within: str) -> list[list[str]]:
    """Normal and High for each treatment and start, and the subjects of each start."""
    found = table.numbers
    found = found[(found["within"] == within) & (found["statistic"] == "percent")]
    starts = [g for g in found["group"].unique() if not g.endswith("Missing")]
    out: list[list[str]] = [[], [], []]
    for start in starts:
        own = found[found["group"] == start].set_index("level")
        out[0].append(f"{own['denominator'].iloc[0]:.0f}")
        for i, level in enumerate(ORDER, 1):
            n, percent = own.loc[level, "count"], own.loc[level, "value"]
            out[i].append(f"{n:.0f} ({percent:.0f})" if n else "0")
    return out


def test_the_shift_at_a_visit_of_the_report() -> None:
    table = laboratory(
        where={"PARAMCD": "ALT", "AVISITN": [4, 12]}, columns=["TRT01A", "BNRIND"],
        row_groups=["PARAMCD", "AVISITN"], denominator_by="BNRIND",
    ).add_count("ANRIND")  # fmt: skip
    assert shifts(table, "PARAMCD = ALT, AVISITN = 4") == [
        ["77", "2", "69", "1", "72", "0"],
        ["77 (100)", "1 (50)", "69 (100)", "0", "72 (100)", "0"],
        ["0", "1 (50)", "0", "1 (100)", "0", "0"],
    ]
    assert shifts(table, "PARAMCD = ALT, AVISITN = 12") == [
        ["66", "1", "49", "1", "50", "0"],
        ["65 (98)", "1 (100)", "48 (98)", "1 (100)", "49 (98)", "0"],
        ["1 (2)", "0", "1 (2)", "0", "1 (2)", "0"],
    ]


WORST: dict[str, Any] = {
    "where": {"PARAMCD": ["ALT", "ALP", "AST", "CK"], "AVISITN": ">0, <=24"},
    "per_subject": {"ANRIND": ["L", "N", "H"]},
    "row_groups": "PARAMCD",
}


def test_the_shift_to_the_worst_value_of_the_report() -> None:
    table = laboratory(columns=["TRT01A", "BNRIND"], denominator_by="BNRIND", **WORST)
    assert shifts(table.add_count("ANRIND"), "PARAMCD = CK") == [
        ["84", "0", "79", "1", "77", "3"],
        ["77 (92)", "0", "74 (94)", "1 (100)", "72 (94)", "1 (33)"],
        ["7 (8)", "0", "5 (6)", "0", "5 (6)", "2 (67)"],
    ]


def test_the_cmh_test_of_the_report_inside_each_start() -> None:
    table = laboratory(**WORST).add_count("ANRIND")
    found = table.add_comparison("p-value", strata="BNRIND", each="variable").numbers
    found = found[found["kind"] == "p-value"]
    assert dict(zip(found["within"].str[-3:].str.strip(" ="), found["text"],
                    strict=True)) == {
        "ALP": "0.611", "ALT": "0.828", "AST": "0.770", "CK": "0.811",
    }  # fmt: skip


# ---- two columns of one data frame


def test_the_sums_and_expected_counts_that_sas_printed() -> None:
    eyes = pd.read_csv(HOME / "sas/examples/freq_eyes_hair/data.csv")
    eyes = eyes.loc[eyes.index.repeat(eyes["count"])].reset_index(drop=True)
    want = expected("fuller", "eyes hair")
    counts = pd.crosstab(eyes["eyes"], eyes["hair"])
    test = ts.stat.chi_square(counts.to_numpy())
    for i, eye in enumerate(counts.index):
        for j, hair in enumerate(counts.columns):
            same(test.more["expected"][i][j], want[f"{eye} {hair}"], f"{eye} {hair}")
    table = ts.table(
        eyes, one_row_per_subject=True, columns="hair", total="All"
    ).add_count("eyes")
    table = table.add_comparison("p-value", each="variable")
    found = table.numbers
    percent = found[found["statistic"] == "percent"]
    for eye in counts.index:
        own = percent[(percent["level"] == eye) & (percent["group"] == "All")]
        same(float(own["count"].iloc[0]), want[f"total {eye}"], eye)
        same(float(own["value"].iloc[0]), want[f"percent {eye}"], eye)
    for hair in counts.columns:
        own = percent[percent["group"] == hair]
        same(float(own["denominator"].iloc[0]), want[f"total {hair}"], hair)
    p = found.loc[found["kind"] == "p-value", "value"].iloc[0]
    assert p == pytest.approx(stats.chi2_contingency(counts).pvalue)


@pytest.mark.parametrize("seed", range(4))
def test_percent_of_the_row_of_the_column_and_of_all(seed: int) -> None:
    """Against ``pandas.crosstab``. Each row of the data is one subject."""
    r = np.random.default_rng(seed)
    data = pd.DataFrame(
        {"start": r.choice([0, 1, 2], 60), "end": r.choice([*"abcd"], 60)}
    )
    for base, normal in (
        ("row_total", "index"),
        ("end", "columns"),
        ("column_n", "all"),
    ):
        want = 100 * pd.crosstab(data["start"], data["end"], normalize=normal)
        table = ts.table(
            data, one_row_per_subject=True, columns="end", **share_of(base)
        )
        if base == "column_n":  # a column of the subjects has an N of its own
            people = ts.subject_data(pd.DataFrame({"id": range(60)}), id="id")
            records = data.assign(id=range(60))
            table = people.table(records, columns="end")
        found = table.add_count("start").numbers
        found = found[found["statistic"] == "percent"]
        assert len(found) == want.size
        for one in found.itertuples():
            assert one.value == pytest.approx(want.loc[int(one.level), one.group])


def test_the_worst_value_after_the_start_by_hand() -> None:
    """Subject 4 has N and then H without a start, and 5 has no value at the end."""
    data = pd.DataFrame(
        {"who": [1, 2, 3, 4, 4, 5], "start": ["L", "N", "N", None, None, "N"],
         "end": ["N", "N", "L", "N", "H", None]}
    )  # fmt: skip
    levels = {"start": ["L", "N", "H"], "end": ["L", "N", "H"]}
    table = ts.table(
        data, id="who", columns="end", levels=levels,
        per_subject={"end": ["L", "N", "H"]},
    ).add_count("start", stats="n")  # fmt: skip
    page = only_page(table)
    assert row(page, "L") == ["0", "1", "0", "0"]
    assert row(page, "N") == ["1", "1", "0", "1"]
    assert row(page, "H") == ["0", "0", "0", "0"]
    assert row(page, "Missing") == ["0", "0", "1", "0"]
    each = ts.table(data, id="who", columns="end", levels=levels).add_count("start")
    stops(lambda: each, "4")


def test_intervals_of_a_percentage_of_r() -> None:
    """``binom.test(3, 10)`` and ``prop.test(3, 10, correct = FALSE)``."""
    data = pd.DataFrame({"sex": [*"FFFMMMMMMM"]})
    table = ts.table(data, one_row_per_subject=True)
    for word, cell in (
        ("n (exact ci)", "3 (6.7, 65.2)"),
        ("n (ci)", "3 (10.8, 60.3)"),
    ):
        page = only_page(table.add_count("sex", stats=word))
        assert [c.replace("  ", " ").replace("( ", "(") for c in row(page, "F")] == [
            cell
        ]
