"""Time to an event: what the tests of the tables before this one knew.

Lung cancer data: ``validation/derive/tables.R`` (package survival of R). Pilot study:
public CDISC data, calculated with the same package. The small cases are by hand.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import ARMS, pilot
from reference import LUNG, SEX, expected
from table_data import only_page, row, stops
from test_table_comparison_r import close, number

import tabsummary as ts

WHO = LUNG.assign(who=range(len(LUNG)))


def lung(data: Any = WHO, stats: Any = None, **words: Any) -> Any:
    table = ts.table(data, id="who", columns="sex", levels=SEX)
    said = {"time": "time", "time_unit": "days", "event": {"event": 1}} | words
    return table.add_survival(**said, **({"stats": stats} if stats else {}))


def test_a_polars_frame_gives_the_same_curve() -> None:
    """The numbers of R themselves: ``test_table_survival.py``."""
    words: dict[str, Any] = {
        "times": [180, 365],
        "stats": ["events (%)", "median (ci)", "event-free (ci)", "at risk"],
    }
    found = lung(pl.from_pandas(WHO), **words)
    assert isinstance(found.numbers, pl.DataFrame)
    want = lung(**words).numbers
    assert found.numbers["value"].to_list() == pytest.approx(want["value"].tolist())
    assert found.numbers["text"].to_list() == want["text"].tolist()


def test_the_skin_events_of_the_pilot_study() -> None:
    levels = {"TRTP": [*ARMS]}
    table = ts.table(pilot("adtte"), id="USUBJID", columns="TRTP", levels=levels)
    table = table.add_survival(
        time="AVAL", time_unit="days", event={"CNSR": 0}, times=[30, 90, 180]
    )
    page = only_page(
        table.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
    )
    assert row(page, "Events") == ["29 (33.7)", "62 (73.8)", "61 (72.6)"]
    assert row(page, "Median (95% CI)") == ["NE", "33 (27, 48)", "36 (23, 46)"]
    assert row(page, "At 30 days")[2] == "53.0 (41.1, 63.6)"
    ratio = row(page, "Hazard ratio (95% CI)")
    assert ratio[1:] == ["4.08 (2.59, 6.42)", "4.92 (3.08, 7.85)"]
    assert row(page, "p-value")[1:] == ["<0.001", "<0.001"]


def test_follow_up_ends_where_the_curve_ends() -> None:
    """The curve of the men is 0 on day 1022. R has no upper limit there, SAS has that
    day (manual of LIFETEST, Figure 74.4)."""
    table = lung(stats="follow-up (ci)")
    for group in ("Men", "Women"):
        want = expected("tables", f"follow-up sex={group}")
        if group == "Men":
            want["ci high"] = (1022, 1e-7)
        for name, ending in (("median", ""), ("ci low", " ci low"),
                             ("ci high", " ci high")):  # fmt: skip
            close(number(table, f"follow-up{ending}", group=group), *want[name], name)


def test_other_units_and_the_last_time_without_an_event() -> None:
    table = lung(stats=["median (ci)", "min, max"], display_unit="months")
    assert row(only_page(table), "Median (95% CI)")[0] == "8.87 (6.97, 10.18)"
    assert any("30.4375" in note for note in only_page(table).notes)
    (cells,) = [c for _, c in only_page(lung(stats="min, max")).rows if any(c)]
    assert cells[0] == "11, 1022+"


def test_at_time_0_everybody_is_free_of_the_event() -> None:
    page = only_page(lung(times=[0, 180], stats=["event-free (se)", "event-free (ci)"]))
    found = [c[0] for _, c in page.rows if any(c)]
    assert found[0] == "100.0 (0.00)"
    assert "100.0 (100.0, 100.0)" in found
    assert "64.9 (4.08)" in found


# ---- small cases by hand

SMALL = pd.DataFrame(
    {"id": range(6), "g": list("AAABBB"), "t": [1, 2, 3, 1, 2, 2],
     "e": [0, 0, 0, 1, 1, 1]}
)  # fmt: skip


def small(data: pd.DataFrame = SMALL, levels: Any = None, **words: Any) -> Any:
    table = ts.table(data, id="id", columns="g", levels=levels or {})
    return table.add_survival(time="t", time_unit="days", event={"e": 1}, **words)


def test_nobody_and_everybody_has_the_event() -> None:
    table = small(times=[1]).add_comparison(
        "hazard ratio (ci)", "p-value", reference="A"
    )
    page = only_page(table)
    assert row(page, "Events") == ["0", "3 (100)"]
    assert row(page, "Median (95% CI)")[0] == "NE"
    assert row(page, "At 1 day") == ["100.0 (NE)", "66.7 (5.4, 94.5)"]
    assert row(page, "Hazard ratio (95% CI)")[1] == "NE"
    assert any("NE, not estimable" in note for note in page.notes)


def test_one_subject_and_a_treatment_without_subjects() -> None:
    one = only_page(small(SMALL.iloc[3:4], times=[1]))
    assert row(one, "Events") == ["1 (100)"]
    table = small(levels={"g": ["A", "B", "C"]})
    page = only_page(
        table.add_comparison("hazard ratio (ci)", "p-value", reference="A")
    )
    assert row(page, "Events")[2] == "0"
    assert row(page, "p-value")[2] == "NE"


def test_the_same_decimals_in_all_sections() -> None:
    """Medians by hand: 6 and 5, then 4.5 and 5."""
    data = pd.DataFrame(
        {"id": range(7), "t": [3, 4, 8, 9, 2, 5, 7], "e": 1, "part": [*"AAAABBB"]}
    )

    def medians(frame: pd.DataFrame) -> list[str]:
        table = ts.table(frame, id="id", row_groups="part").add_survival(
            time="t", time_unit="months", event={"e": 1}, stats="median"
        )
        return [c[0] for _, c in only_page(table).rows if c[0][:1].isdigit()]

    assert medians(data) == ["6.0", "5.0"]
    data.loc[2, "t"] = 5
    assert medians(data) == ["4.5", "5.0"]


def test_subjects_without_a_stratum_are_told() -> None:
    data = WHO.assign(ecog=WHO["ecog"].where(WHO.index > 2))
    table = lung(data).add_comparison("p-value", reference="Men", strata="ecog")
    (note,) = [n for n in only_page(table).notes if "missing stratum" in n]
    assert note == "Excluded from the comparison: 3 subjects with a missing stratum."


def test_a_negative_time_stops() -> None:
    stops(lambda: small(SMALL.assign(t=[-1, 2, 3, 1, 2, 2])).pages, "negative|below 0")
