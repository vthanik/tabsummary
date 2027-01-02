"""Which column is the change of another one, so that both get the same decimals.

It is looked for only where a subject has several records, and quickly in wide data.
"""

from __future__ import annotations

from typing import Any
from unittest import mock

import numpy as np
import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts
from tabsummary import _print


def wide(columns: int, rows: int) -> pd.DataFrame:
    r = np.random.default_rng(3)
    data = {f"v{i}": r.normal(50, 9, rows).round(i % 4) for i in range(columns)}
    return pd.DataFrame(data).assign(id=range(rows))


def visits(subjects: int) -> pd.DataFrame:
    """Four visits, the first one is baseline."""
    r = np.random.default_rng(4)
    at = np.repeat(range(subjects), 4)
    start = r.integers(60, 90, subjects)[at]
    value = np.where(np.arange(len(at)) % 4, start + r.integers(-9, 9, len(at)), start)
    return pd.DataFrame(
        {
            "id": at, "visit": [1, 2, 3, 4] * subjects, "value": value,
            "chg": value - start,
            "count": r.integers(150, 400, len(at)) * 1000,
            "ratio": r.uniform(0.11, 0.44, len(at)).round(2),
        }
    )  # fmt: skip


def cells(data: pd.DataFrame, *names: str, **words: str) -> list[list[str]]:
    """The cells of the last variable. A variable on its own stands beside the visit."""
    page = only_page(ts.table(data, id="id", **words).add_summary(*names, stats="mean"))
    return [c for text, c in page.rows if len(names) == 1 or names[-1] in text]


def test_one_record_for_each_subject_has_no_change() -> None:
    data = wide(12, 50)
    names = [n for n in data if n != "id"]
    with mock.patch.object(_print, "is_change") as asked:
        _ = ts.table(data, id="id").add_summary(*names).pages
    assert not asked.called


def test_a_small_number_beside_a_large_one_keeps_its_decimals() -> None:
    """250000 less 0.27 is 250000 again, if only six digits count."""
    for data, words in (
        (visits(100).query("visit == 1"), {}),
        (visits(100), {"row_groups": "visit"}),
    ):
        alone = cells(data, "ratio", **words)
        assert cells(data, "count", "ratio", **words) == alone
        mean = data.groupby("visit")["ratio"].mean().iloc[0]
        assert alone[0][0] == f"{mean:.3f}"


def test_a_large_part_of_the_subjects_decides_as_all_of_them_do() -> None:
    data = visits(6000)
    value, subject = data["value"].to_numpy(float), data["id"].to_numpy()
    r = np.random.default_rng(5)
    for share, want in ((0.0, True), (0.1, True), (0.4, False), (1.0, False)):
        other = r.random(len(data)) < share
        change = np.where(other, r.integers(20, 40, len(data)), data["chg"]).astype(
            float
        )
        assert _print.is_change(value[None], change, subject).tolist() == [want], share


@pytest.mark.parametrize("subjects", [100, 3000])
def test_many_variables_with_several_records_are_looked_at_together(
    subjects: int,
) -> None:
    """Else 200 variables are 19,900 pairs, and the table needs 15 seconds."""
    data = wide(30, 4 * subjects)
    data = data.assign(id=np.repeat(range(subjects), 4), visit=[1, 2, 3, 4] * subjects)
    names = [n for n in data if n.startswith("v") and n != "visit"]
    with mock.patch.object(
        _print, "_share_of_starts", wraps=_print._share_of_starts
    ) as asked:
        _ = ts.table(data, id="id", row_groups="visit").add_summary(*names).pages
    assert 0 < asked.call_count <= 30


def test_the_place_of_a_subject_does_not_decide() -> None:
    """Only the odd subjects have records. By hand with pandas: 0.1478 and 5.0488."""
    r = np.random.default_rng(4)
    at = np.repeat(range(6000), 4)
    first = np.arange(len(at)) % 4 == 0
    start = r.normal(75, 9, 6000).round(1)[at]
    value = np.where(first, start, (start + r.normal(0, 5, len(at))).round(1))
    change = np.where(first, np.nan, (value - start).round(1))
    data = pd.DataFrame(
        {"id": at, "visit": [1, 2, 3, 4] * 6000, "value": value, "chg": change}
    )
    data = data[data["id"] % 2 == 1]
    study = ts.subject_data(
        pd.DataFrame({"id": range(6000), "arm": "A"}), id="id", by="arm"
    )
    table = study.table(data, row_groups="visit").add_summary(
        "value", "chg", stats=["mean", "sd"]
    )
    own = data.query("visit == 2")["chg"]
    want = [f"{own.mean():.1f}", f"{own.std():.2f}"]
    rows = only_page(table).rows
    at_2 = [text for text, _ in rows].index("2")
    spot = [text for text, _ in rows].index("chg", at_2)
    assert [cells[0] for _, cells in rows[spot + 1 : spot + 3]] == want


@pytest.mark.parametrize("subjects", [3, 40, 6000])
def test_the_same_answer_as_one_look_at_each_record(subjects: int) -> None:
    """The change, the change in percent, and columns that are almost the change."""
    r = np.random.default_rng(subjects)
    at = np.repeat(range(subjects), 4)
    start = r.normal(75, 9, subjects).round(1)[at]
    value = (start + r.normal(0, 5, len(at))).round(1)
    value[::4] = start[::4]
    for bad in (0.0, 0.15, 0.3, 0.9):
        other = r.random(len(at)) < bad
        seen = np.where(other, r.normal(75, 9, len(at)).round(3), value)
        seen[r.random(len(at)) < 0.1] = np.nan
        for change in (value - start, 100 * (value - start) / start):
            want = by_hand(seen, change, at) >= 0.8
            found = _print.is_change(np.array([seen, start * 0 + 1]), change, at)
            assert found.tolist() == [want, False], (bad, subjects)


def by_hand(value: Any, change: Any, subject: Any) -> float:
    """The share of the records with a baseline value, one record after the other."""
    best = 0.0
    for starts in (value - change, value / (1 + change / 100)):
        own: dict[int, list[float]] = {}
        for i, one in enumerate(value):
            own.setdefault(subject[i], []).append(round(one, 4))
            if change[i]:
                own[subject[i]].append(round(starts[i], 4))
        hits = [
            own[subject[i]].count(round(starts[i], 4)) > 1
            for i in range(len(value))
            if change[i] and not np.isnan(value[i])
        ]
        best = max(best, sum(hits) / len(hits))
    return best
