"""What each example program prints is kept as text in ``printed/``.

A file here proves nothing about a formula: the numbers were counted again by hand or
by other programs elsewhere. It shows when a change of the package or of an example
changes a page that nobody wanted to change. After a wanted change:
``PRINTED=write pytest tests/docs/test_printed.py``, then read the difference.
"""

from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from tabsummary.plot.figure import Figure

EXAMPLES = Path(__file__).parents[2] / "docs/examples"
PRINTED = Path(__file__).parent / "printed"
NAMES = sorted(path.stem for path in EXAMPLES.glob("*.py"))


def text_of(figure: Figure) -> str:
    numbers = figure.numbers
    if isinstance(numbers, pl.DataFrame):
        numbers = numbers.to_pandas()
    lines = [" | ".join(map(str, numbers.columns))]
    for row in numbers.head(200).itertuples(index=False):
        lines.append(
            " | ".join(f"{x:.5g}" if isinstance(x, float) else str(x) for x in row)
        )
    return f"{figure!r}\n" + "\n".join(lines)


def printed_by(monkeypatch: pytest.MonkeyPatch, code: str, name: str) -> str:
    """Everything that a program saves, as text."""
    import tabreport as tr

    made: list[str] = []
    drawn: list[Figure] = []
    start = tr.Report.__init__

    def begin(self: tr.Report, data: Any, *args: Any, **words: Any) -> None:
        if isinstance(data, Figure):
            drawn.append(data)
        start(self, data, *args, **words)

    monkeypatch.setattr(tr.Report, "__init__", begin)
    monkeypatch.setattr(
        tr.Report, "save", lambda self, *_, **__: made.append(str(self))
    )
    monkeypatch.setattr(
        Figure, "save", lambda self, *_, **__: drawn.append(self) or made.append("")
    )
    monkeypatch.chdir(EXAMPLES)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        exec(compile(code, name, "exec"), {"__name__": "example"})
    assert made, "the program saves nothing"
    figures = [text_of(one) for one in {id(x): x for x in drawn}.values()]
    return "\n\n".join(filter(None, [*made, *figures])) + "\n"


@pytest.mark.parametrize("name", NAMES)
def test_an_example_prints_what_it_printed(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    file = EXAMPLES / f"{name}.py"
    text = printed_by(monkeypatch, file.read_text("utf-8"), str(file))
    kept = PRINTED / f"{name}.txt"
    if os.environ.get("PRINTED") == "write":
        kept.parent.mkdir(exist_ok=True)
        kept.write_text(text, "utf-8")
    assert text == kept.read_text("utf-8")


def test_no_text_is_left_of_an_example_that_is_gone() -> None:
    assert sorted(path.stem for path in PRINTED.glob("*.txt")) == NAMES
