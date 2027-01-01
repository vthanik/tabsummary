"""A number of an example table can be found by its row, its column and its name.

The programs run as in `test_printed`, without the files that they save.
"""

from __future__ import annotations

import runpy
from typing import Any

import narwhals.stable.v2 as nw
import pytest
import tabreport as tr
from test_printed import EXAMPLES, NAMES

from tabsummary._table import Table
from tabsummary.plot.figure import Figure

KEY = [
    "page", "kind", "row", "column", "level", "within", "group", "versus",
    "statistic",
]  # fmt: skip


def test_each_number_of_each_example_has_a_key_of_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tables: list[Table] = []
    start = tr.Report.__init__

    def begin(self: tr.Report, data: Any, *args: Any, **words: Any) -> None:
        if isinstance(data, Table):
            tables.append(data)
        start(self, data, *args, **words)

    monkeypatch.setattr(tr.Report, "__init__", begin)
    monkeypatch.setattr(tr.Report, "save", lambda self, *_, **__: self)
    monkeypatch.setattr(Figure, "save", lambda self, *_, **__: self)
    monkeypatch.chdir(EXAMPLES)
    seen, unclear = 0, {}
    for name in NAMES:
        tables.clear()
        runpy.run_path(f"{name}.py")
        for table in {id(x): x for x in tables}.values():
            seen += 1
            numbers = nw.from_native(table.numbers, eager_only=True)
            values: dict[Any, set[str]] = {}
            for one in numbers.iter_rows(named=True):
                key = tuple(one[x] for x in KEY)
                values.setdefault(key, set()).add(f"{one['value']} {one['text']}")
            if several := {k: v for k, v in values.items() if len(v) > 1}:
                unclear[name] = next(iter(several.items()))
    assert seen > 100, "the programs make no tables"
    assert not unclear
