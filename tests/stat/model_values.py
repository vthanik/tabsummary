"""What the tests of the models share: the data, and the values that must come out.

``validation/expected/models_sas.csv`` (printed SAS output) and ``models_r.csv``
come from ``validation/derive/models_sas.R`` and ``models_r.R``.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest

from tabsummary.stat._fit import Fit, Row, TestRow

ROOT = Path(__file__).parents[2] / "validation"
Values = dict[str, tuple[float, float]]


def _read(name: str) -> dict[str, Values]:
    out: dict[str, Values] = defaultdict(dict)
    with (ROOT / f"expected/{name}.csv").open() as f:
        for r in csv.DictReader(f):
            assert r["element"] not in out[r["test"]], (r["test"], r["element"])
            out[r["test"]][r["element"]] = float(r["value"]), float(r["tolerance"])
    return dict(out)


SAS, R = _read("models_sas"), _read("models_r")
FULLER = _read("fuller")
"""SAS and R, from ``validation/derive/fuller.R``: how well a model fits."""


def data(name: str) -> dict[str, list[Any]]:
    """A public data set by column. Numbers are numbers, empty is ``None``."""
    folder = ROOT / "data"
    path = folder / f"models_{name}.csv"
    with (path if path.exists() else folder / f"{name}.csv").open() as f:
        rows = list(csv.DictReader(f))
    return {k: [_value(r[k]) for r in rows] for k in rows[0]}


def _value(text: str) -> Any:
    if text in ("", "NA"):
        return None
    try:
        x = float(text)
    except ValueError:
        return text
    return int(x) if x == int(x) and "." not in text else x


def printed(test: str, ours: dict[str, Any]) -> None:
    """Every number equals the printed one of SAS, in each digit."""
    for name, value in ours.items():
        expected, half_a_digit = SAS[test][name]
        assert value == pytest.approx(expected, abs=half_a_digit, rel=0), name


def same(
    test: str, ours: dict[str, Any], *, all_of: bool = True, near_0: float = 1e-9
) -> None:
    """Every number equals that of R, to the (relative) tolerance of the file.

    ``near_0`` is absolute, for a limit that happens to lie close to 0.
    """
    expected = R[test]
    if all_of:
        assert set(expected) == set(ours)
    for name, value in ours.items():
        want, tolerance = expected[name]
        if math.isnan(want):
            assert math.isnan(value), name
        else:
            assert value == pytest.approx(want, rel=tolerance, abs=near_0), name


def r_name(row: Row) -> str:
    """The name that R glues together: ``armHigh:sexM``."""
    if row.columns == ("intercept",):
        return "(Intercept)"
    return ":".join(
        c if v is None else f"{c}{v}"
        for c, v in zip(row.columns, row.levels, strict=True)
    )


FIELDS = ("estimate", "std_error", "conf_low", "conf_high")


def by_name(
    rows: Iterable[Row], fields: tuple[str, ...] = FIELDS
) -> dict[str, float | None]:
    return {f"{r_name(r)} {f}": getattr(r, f) for r in rows for f in fields}


def by_test(tests: Iterable[TestRow], field: str = "statistic") -> dict[str, float]:
    name = "type3" if field == "statistic" else field
    return {f"{t.column.replace('*', ':')} {name}": getattr(t, field) for t in tests}


def as_emmeans(fit: Fit) -> dict[str, float | None]:
    """The adjusted means and differences, named as in models_r.R."""
    out: dict[str, float | None] = {}
    for m in fit.means or ():
        out[f"mean {m.level}"], out[f"mean {m.level} std_error"] = (
            m.estimate,
            m.std_error,
        )
    for d in fit.differences or ():
        for f in (*FIELDS, "p_value", "df"):
            out[f"difference {d.level} - {d.reference} {f}"] = getattr(d, f)
    return out


def one(rows: Iterable[Any], level: Any, reference: Any = None, **at: Any) -> Any:
    """The one row of this level (against this reference)."""
    found = [
        r
        for r in rows
        if r.level == level
        and (reference is None or r.reference == reference)
        and dict(r.at) == at
    ]
    assert len(found) == 1, [(r.level, r.reference, r.at) for r in rows]
    return found[0]


def mirrored(a: Row, b: Row) -> None:
    """``b`` compares the same two the other way round."""
    assert (a.level, a.reference) == (b.reference, b.level)
    assert a.conf_low is not None and a.conf_high is not None
    assert (b.estimate, b.conf_low, b.conf_high) == pytest.approx(
        (-a.estimate, -a.conf_high, -a.conf_low), rel=1e-7
    )
    assert (b.p_value, b.std_error) == pytest.approx((a.p_value, a.std_error), rel=1e-7)
